// The driver's connection to the fleet hub: sign-in, "my vehicle" data, live updates and decisions.
// The hub only ever sends this account the vehicles assigned to it.
import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

import 'models.dart';

/// In a browser the page's own address is the hub: whatever serves the page passes /api and /ws on.
final defaultHub = kIsWeb ? Uri.base.origin : 'https://hub.example.com';

enum LinkState { signedOut, connecting, connected, reconnecting }

class HubException implements Exception {
  final String message;
  final int? status;
  HubException(this.message, [this.status]);
  @override
  String toString() => message;
}

class ChatTurn {
  final String question;
  String? answer, error;
  ChatTurn(this.question);
  bool get pending => answer == null && error == null;
}

class DriverService extends ChangeNotifier {
  String hubUrl = defaultHub;
  String email = '';
  String? _token;
  bool restoring = true;

  LinkState link = LinkState.signedOut;
  List<String> myVehicles = [];
  final Map<String, Vehicle> _vehicles = {};
  String? selected;
  List<FleetEvent> events = [];
  final List<double> speedHistory = [];

  WebSocketChannel? _ws;
  StreamSubscription? _sub;
  Timer? _ping, _retry, _clock;
  int _backoff = 1;
  bool _changingPassword = false; // the old token stops working before the new one arrives

  bool get signedIn => _token != null;
  Vehicle? get vehicle => selected == null ? null : _vehicles.putIfAbsent(selected!, () => Vehicle.empty(selected!));

  // ---------------- session ----------------
  Future<void> restore() async {
    final p = await SharedPreferences.getInstance();
    hubUrl = p.getString('hubUrl') ?? defaultHub;
    email = p.getString('email') ?? '';
    selected = p.getString('selected');
    _token = p.getString('token');
    if (_token != null) await _start();
    restoring = false;
    notifyListeners();
  }

  String _normalise(String url) {
    var u = url.trim();
    if (u.isEmpty) return defaultHub;
    if (!u.startsWith('http://') && !u.startsWith('https://')) u = 'https://$u';
    while (u.endsWith('/')) {
      u = u.substring(0, u.length - 1);
    }
    return u;
  }

  Future<void> signIn(String url, String mail, String password) => _enter(
      url, '/api/v1/auth/login', {'email': mail.trim(), 'password': password}, mail, 'Sign-in failed');

  /// First sign-in with the one-time code from the invitation (or a "forgot password" email).
  Future<void> acceptInvite(String url, String mail, String code, String password) => _enter(
      url, '/api/v1/auth/accept-invite', {'email': mail.trim(), 'code': code.trim(), 'password': password}, mail,
      'That code is wrong or has expired');

  /// Always answers the same way, whether or not the address is known.
  Future<String> forgotPassword(String url, String mail) async {
    final r = await _anonymous(_normalise(url), '/api/v1/auth/forgot', {'email': mail.trim()});
    if (r.statusCode == 429) throw HubException(_detail(r) ?? 'Too soon. Wait a few minutes and try again.');
    if (r.statusCode == 503) throw HubException(_detail(r) ?? 'Email is not available right now.');
    if (r.statusCode != 200) throw HubException(_detail(r) ?? 'Request failed (${r.statusCode}).');
    try {
      final m = (jsonDecode(r.body) as Map)['message'];
      if (m is String && m.isNotEmpty) return m;
    } catch (_) {}
    return 'If that address has an account, a code is on its way.';
  }

  Future<http.Response> _anonymous(String base, String path, Map<String, dynamic> body) async {
    try {
      return await http
          .post(Uri.parse('$base$path'), headers: {'Content-Type': 'application/json'}, body: jsonEncode(body))
          .timeout(const Duration(seconds: 15));
    } on TimeoutException {
      throw HubException('The service did not answer. Check your internet connection.');
    } catch (_) {
      throw HubException('Could not reach the vehicle service at $base.');
    }
  }

  Future<void> _enter(String url, String path, Map<String, dynamic> payload, String mail, String failure) async {
    final base = _normalise(url);
    final r = await _anonymous(base, path, payload);
    if (r.statusCode == 403) {
      throw HubException('That is a fleet staff account. Sign in with your vehicle owner account.');
    }
    if (r.statusCode == 429) throw HubException('Too many attempts. Wait a minute and try again.');
    if (r.statusCode != 200) throw HubException(_detail(r) ?? '$failure (${r.statusCode}).');
    final body = jsonDecode(r.body) as Map<String, dynamic>;
    final user = (body['user'] as Map?) ?? {};
    if (user['role'] != null && user['role'] != 'owner') {
      throw HubException('This app is for vehicle owners. That account has a different role.');
    }
    hubUrl = base;
    email = (user['email'] ?? mail.trim().toLowerCase()).toString();
    _token = body['token'] as String;
    final p = await SharedPreferences.getInstance();
    await p.setString('hubUrl', hubUrl);
    await p.setString('email', email);
    await p.setString('token', _token!);
    await _start();
  }

  Future<void> signOut() async {
    _stop();
    _token = null;
    _vehicles.clear();
    _chats.clear();
    myVehicles = [];
    events = [];
    selected = null;
    link = LinkState.signedOut;
    final p = await SharedPreferences.getInstance();
    await p.remove('token');
    await p.remove('selected');
    notifyListeners();
  }

  Future<void> _start() async {
    link = LinkState.connecting;
    notifyListeners();
    try {
      await refresh();
    } catch (_) {
      // offline right now: the live link keeps retrying
    }
    if (_token == null) return;
    _connect();
    _clock ??= Timer.periodic(const Duration(seconds: 1), (_) => notifyListeners());
  }

  void _stop() {
    _ping?.cancel();
    _retry?.cancel();
    _clock?.cancel();
    _clock = null;
    _sub?.cancel();
    _ws?.sink.close();
    _ws = null;
  }

  // ---------------- REST ----------------
  Map<String, String> get _auth => {'Authorization': 'Bearer $_token', 'Content-Type': 'application/json'};

  String? _detail(http.Response r) {
    try {
      final d = jsonDecode(r.body);
      if (d is Map && d['detail'] is String) return d['detail'] as String;
    } catch (_) {}
    return null;
  }

  Future<dynamic> _request(Future<http.Response> Function() send, {Duration timeout = const Duration(seconds: 15)}) async {
    final sentWith = _token;
    final http.Response r;
    try {
      r = await send().timeout(timeout);
    } on TimeoutException {
      throw HubException('The service did not answer in time.');
    } catch (_) {
      throw HubException('No connection to the vehicle service.');
    }
    if (r.statusCode == 401) {
      // a refusal of a token that is being replaced does not end the session
      if (!_changingPassword && sentWith == _token) await signOut();
      throw HubException('Your session expired. Sign in again.');
    }
    if (r.statusCode != 200) {
      throw HubException(_detail(r) ?? (r.statusCode == 422 ? 'That did not work. Try again.' : 'Request failed (${r.statusCode}).'), r.statusCode);
    }
    return jsonDecode(r.body);
  }

  Future<dynamic> _get(String path) => _request(() => http.get(Uri.parse('$hubUrl$path'), headers: _auth));
  Future<dynamic> _post(String path, Map<String, dynamic> body) =>
      _request(() => http.post(Uri.parse('$hubUrl$path'), headers: _auth, body: jsonEncode(body)));

  /// My vehicles (from the account, never hard-coded) and their latest state.
  Future<void> refresh() async {
    final me = await _get('/api/v1/me') as Map<String, dynamic>;
    final list = await _get('/api/v1/vehicles') as List;
    _setMyVehicles(((me['vehicles'] as List?) ?? []).map((e) => e.toString()).toList(), list);
    notifyListeners();
    if (selected != null) await loadEvents().catchError((_) {});
    await loadFaults();
    await loadHealth();
  }

  /// The plain-language health report: banner, summary and items.
  Future<void> loadHealth([String? vid]) async {
    vid ??= selected;
    if (vid == null) return;
    try {
      final j = await _get('/api/v1/vehicles/$vid/health') as Map;
      _of(vid).health = HealthReport.fromJson(j.cast<String, dynamic>());
      notifyListeners();
    } on HubException {
      // keep the last report
    }
  }

  /// Questions and answers kept in memory only, per vehicle; they are gone when the app closes.
  final Map<String, List<ChatTurn>> _chats = {};
  List<ChatTurn> chatFor(String vid) => _chats.putIfAbsent(vid, () => []);

  /// A question about the vehicle. Read-only: the assistant cannot control anything.
  Future<void> ask(String question) async {
    final vid = selected;
    if (vid == null) return;
    final turn = ChatTurn(question.trim());
    chatFor(vid).add(turn);
    notifyListeners();
    try {
      final res = await _request(
          () => http.post(Uri.parse('$hubUrl/api/v1/vehicles/$vid/assistant'),
              headers: _auth, body: jsonEncode({'question': turn.question})),
          timeout: const Duration(seconds: 150)) as Map;
      turn.answer = res['answer']?.toString() ?? '';
    } on HubException catch (e) {
      turn.error = e.message;
    }
    notifyListeners();
  }

  /// Asks the vehicle which faults are active now; the hub forgets them when it restarts.
  Future<void> loadFaults() async {
    final v = vehicle;
    if (v == null || !v.online) return;
    try {
      final data = await check('faults', v.vid);
      v.vehicleFaults = [
        for (final f in (data['active'] as List?) ?? [])
          if (f is Map && f['code'] != null) f.cast<String, dynamic>()
      ];
      notifyListeners();
    } on HubException {
      // offline or no answer: keep what we have
    }
  }

  /// Replaces the set of my vehicles; anything no longer mine is forgotten.
  void _setMyVehicles(List<String> ids, List<dynamic> states) {
    for (final j in states) {
      final v = Vehicle.fromJson((j as Map).cast<String, dynamic>());
      _merge(v);
    }
    myVehicles = [...ids]..sort();
    _vehicles.removeWhere((id, _) => !myVehicles.contains(id));
    _pickSelected();
  }

  void _merge(Vehicle v) => _vehicles[v.vid] = _vehicles[v.vid]?.mergeSummary(v) ?? v;

  void _pickSelected() {
    if (selected == null || !myVehicles.contains(selected)) {
      selected = myVehicles.isEmpty ? null : myVehicles.first;
      speedHistory.clear();
      events = [];
      if (selected != null) _send({'op': 'sub', 'vid': selected});
    }
  }

  /// A read-only question to the vehicle: components, faults, can, system or ota.
  Future<Map<String, dynamic>> check(String resource, [String? vid]) async {
    final res = await _get('/api/v1/vehicles/${vid ?? selected}/diag/$resource') as Map<String, dynamic>;
    if (res['ok'] != true) throw HubException('The vehicle could not answer that.');
    return ((res['data'] as Map?) ?? {}).cast<String, dynamic>();
  }

  // ---------------- companion lock (brake on / off, only in the vehicle's Auto mode) ----------------
  /// Vehicles for which the hub said the feature is off (503): the section stays hidden.
  final Set<String> lockFeatureOff = {};
  bool? lockPending; // the state asked for, until the vehicle confirms it
  String? lockPendingVid, lockNote;
  bool lockNoteIsError = false;
  Timer? _lockTimer;
  Duration lockTimeout = const Duration(seconds: 10);

  /// Asks the vehicle to apply (true) or release (false) its brake. The result arrives as a "lock" message.
  Future<void> setLock(bool locked) async {
    final vid = selected;
    if (vid == null || lockPending != null) return;
    lockPending = locked;
    lockPendingVid = vid;
    lockNote = 'Waiting for vehicle...';
    lockNoteIsError = false;
    notifyListeners();
    try {
      await _post('/api/v1/vehicles/$vid/lock', {'locked': locked});
    } on HubException catch (e) {
      _lockDone(e.status == 503 ? null : (e.status == 429 ? 'Please wait a moment and try again.' : e.message), true);
      if (e.status == 503) lockFeatureOff.add(vid);
      notifyListeners();
      return;
    }
    _lockTimer?.cancel();
    _lockTimer = Timer(lockTimeout, () {
      if (lockPending != null) {
        _lockDone('No confirmation from the vehicle', true);
        notifyListeners();
      }
    });
  }

  void _lockDone(String? note, bool error) {
    _lockTimer?.cancel();
    lockPending = null;
    lockPendingVid = null;
    lockNote = note;
    lockNoteIsError = error;
  }

  Future<void> select(String vid) async {
    _lockDone(null, false);
    if (selected != null) _send({'op': 'unsub', 'vid': selected});
    selected = vid;
    speedHistory.clear();
    events = [];
    _send({'op': 'sub', 'vid': vid});
    notifyListeners();
    (await SharedPreferences.getInstance()).setString('selected', vid);
    await loadEvents().catchError((_) {});
    await loadFaults();
    await loadHealth();
  }

  Future<void> loadEvents() async {
    final vid = selected;
    if (vid == null) return;
    final list = await _get('/api/v1/vehicles/$vid/events?limit=40') as List;
    if (vid != selected) return;
    events = list.map((e) => FleetEvent.fromRest(vid, e as Map<String, dynamic>)).toList();
    notifyListeners();
  }

  Future<void> updateDecision(String action, {int? minutes}) =>
      _post('/api/v1/vehicles/$selected/ota', {'action': action, if (minutes != null) 'minutes': minutes});

  /// The hub answers with a new token, which replaces the stored one.
  Future<void> changePassword(String current, String next) async {
    if (next.length < 8 || next.length > 72) throw HubException('Use 8 to 72 characters.');
    _changingPassword = true;
    try {
      final res = await _post('/api/v1/me/password', {'current': current, 'new': next}) as Map<String, dynamic>;
      final token = res['token'] as String?;
      if (token == null) return;
      _token = token;
      await (await SharedPreferences.getInstance()).setString('token', token);
      _connect(); // the live link must use the new token too
    } finally {
      _changingPassword = false;
    }
  }

  // ---------------- live link ----------------
  void _connect() {
    _retry?.cancel();
    _sub?.cancel();
    _ws?.sink.close();
    final base = hubUrl.replaceFirst(RegExp(r'^http'), 'ws');
    try {
      _ws = WebSocketChannel.connect(Uri.parse('$base/ws?token=${Uri.encodeComponent(_token ?? '')}'));
    } catch (_) {
      _reconnect();
      return;
    }
    final channel = _ws!;
    _sub = channel.stream.listen(_onMessage, onError: (_) => _lost(channel), onDone: () => _lost(channel));
    channel.ready.then((_) {
      if (!identical(channel, _ws)) return;
      link = LinkState.connected;
      _backoff = 1;
      if (selected != null) _send({'op': 'sub', 'vid': selected});
      _ping?.cancel();
      _ping = Timer.periodic(const Duration(seconds: 10), (_) => _send({'op': 'ping'}));
      notifyListeners();
    }).catchError((_) => _lost(channel));
  }

  /// The live link closed or was refused. A dead session shows up as close code 4401 on an open
  /// socket or as a refused handshake, so ask the hub: a 401 from /me signs out.
  void _lost(WebSocketChannel channel) {
    if (!identical(channel, _ws) || _token == null || (_retry?.isActive ?? false)) return;
    _reconnect();
    _get('/api/v1/me').catchError((_) => null);
  }

  /// A "fleet" message leaves out vehicles that have never connected; the account lists them all.
  Future<void> _onFleet(List<dynamic> states) async {
    try {
      final me = await _get('/api/v1/me') as Map<String, dynamic>;
      _setMyVehicles(((me['vehicles'] as List?) ?? []).map((e) => e.toString()).toList(), states);
      notifyListeners();
      await loadFaults();
      await loadHealth();
    } on HubException {
      // keep what we have; the next connect sends the list again
    }
  }

  void _reconnect() {
    if (_token == null) return;
    _ping?.cancel();
    if (_retry?.isActive ?? false) return;
    link = LinkState.reconnecting;
    notifyListeners();
    _retry = Timer(Duration(seconds: _backoff), () {
      _backoff = (_backoff * 2).clamp(1, 15);
      _connect();
    });
  }

  void _send(Map<String, dynamic> m) {
    try {
      _ws?.sink.add(jsonEncode(m));
    } catch (_) {}
  }

  Vehicle _of(String vid) => _vehicles.putIfAbsent(vid, () => Vehicle.empty(vid));

  void _onMessage(dynamic raw) {
    final Map<String, dynamic> m;
    try {
      m = jsonDecode(raw as String) as Map<String, dynamic>;
    } catch (_) {
      return;
    }
    final vid = m['vid'] as String?;
    switch (m['type']) {
      case 'fleet':
        // Sent on connect and whenever my vehicles change.
        _onFleet(m['vehicles'] as List);
        break;
      case 'summary':
      case 'snapshot':
        _merge(Vehicle.fromJson((m['vehicle'] as Map).cast<String, dynamic>()));
        break;
      case 'presence':
        final v = _of(vid!);
        final wasOnline = v.online;
        v.presence = m['presence'].toString();
        if (vid == selected && v.online != wasOnline) {
          loadFaults();
          loadHealth();
        }
        break;
      case 'live':
        final v = _of(vid!);
        v.applyLive((m['s'] as Map).cast<String, dynamic>(), (m['t'] as Map?)?.cast<String, dynamic>());
        if (vid == selected) {
          speedHistory.add(v.speed);
          if (speedHistory.length > 120) speedHistory.removeAt(0);
        }
        break;
      case 'event':
        final e = FleetEvent.fromWs(m);
        if (e.type == 'fault') {
          _of(e.vid).applyFaultEvent(e.code, e.state == 'cleared', (m['event'] as Map).cast<String, dynamic>());
        }
        if (e.vid == selected) {
          events = [e, ...events].take(60).toList();
          if (e.type == 'fault') loadHealth();
        }
        break;
      case 'dbw':
        final v = _of(vid!);
        v.hasLockFields = true;
        v.dbw = m['dbw'] is Map ? DbwState.fromJson((m['dbw'] as Map).cast<String, dynamic>()) : null;
        break;
      case 'lock':
        final v = _of(vid!);
        v.hasLockFields = true;
        v.lock = m['lock'] is Map ? VehicleLock.fromJson((m['lock'] as Map).cast<String, dynamic>()) : null;
        final l = v.lock;
        if (l != null && lockPending != null && vid == lockPendingVid && (l.locked == lockPending || !l.ok)) {
          _lockDone(l.ok ? null : (l.reason ?? 'The vehicle refused the request.'), !l.ok);
        }
        break;
      case 'ota':
        _of(vid!).ota = OtaState.fromJson((m['ota'] as Map).cast<String, dynamic>());
        break;
    }
    notifyListeners();
  }

  /// Fills the app with sample data without a hub (screen previews and tests only).
  @visibleForTesting
  void preview(Vehicle v, List<FleetEvent> history) {
    _token = 'preview';
    restoring = false;
    link = LinkState.connected;
    myVehicles = [v.vid];
    _vehicles[v.vid] = v;
    selected = v.vid;
    events = history;
    speedHistory.addAll([0, 1.2, 2.5, 3.8, 5.1, 6, 6, 5.2, 4.1]);
    notifyListeners();
  }

  @override
  void dispose() {
    _stop();
    super.dispose();
  }
}
