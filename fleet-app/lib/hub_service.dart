// Connection to the SDV fleet hub (see sdv-platform/docs/CONTRACT.md).
// REST for login, fleet, history, diagnostics and commands; one WebSocket for live updates.
// Everything goes over the internet to one hub address; reconnects by itself.
import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:web_socket_channel/web_socket_channel.dart';

import 'models.dart';

enum LinkState { signedOut, connecting, connected, reconnecting }

class HubException implements Exception {
  final String message;
  HubException(this.message);
  @override
  String toString() => message;
}

class HubService extends ChangeNotifier {
  String hubUrl = '';
  String email = '';
  String role = 'viewer';
  String? _token;

  LinkState link = LinkState.signedOut;
  final Map<String, Vehicle> vehicles = {};
  final List<FleetEvent> events = [];
  String? watching;
  final List<double> speedHistory = [];
  int? lastRttMs;

  WebSocketChannel? _ws;
  StreamSubscription? _wsSub;
  Timer? _pingTimer;
  Timer? _reconnectTimer;
  Timer? _ageTimer;
  int _backoff = 1;

  bool get signedIn => _token != null;
  bool get isEngineer => role == 'engineer' || role == 'admin';

  // ---------------- session ----------------
  Future<void> restore() async {
    final p = await SharedPreferences.getInstance();
    hubUrl = p.getString('hubUrl') ?? 'https://hub.example.com';
    email = p.getString('email') ?? '';
    role = p.getString('role') ?? 'viewer';
    _token = p.getString('token');
    if (_token != null && hubUrl.isNotEmpty) {
      await _start();
    }
    notifyListeners();
  }

  String _normalise(String url) {
    var u = url.trim();
    if (u.isEmpty) return u;
    if (!u.startsWith('http://') && !u.startsWith('https://')) u = 'https://$u';
    while (u.endsWith('/')) {
      u = u.substring(0, u.length - 1);
    }
    return u;
  }

  Future<void> signIn(String url, String mail, String password) async {
    final base = _normalise(url);
    final http.Response r;
    try {
      r = await http
          .post(Uri.parse('$base/api/v1/auth/login'),
              headers: {'Content-Type': 'application/json'},
              body: jsonEncode({'email': mail.trim(), 'password': password}))
          .timeout(const Duration(seconds: 15));
    } on TimeoutException {
      throw HubException('The hub did not answer. Check the address and your internet connection.');
    } catch (e) {
      throw HubException('Could not reach the hub at $base.');
    }
    if (r.statusCode != 200) {
      throw HubException(_detail(r) ?? 'Sign-in failed (${r.statusCode}).');
    }
    final body = jsonDecode(r.body) as Map<String, dynamic>;
    hubUrl = base;
    email = mail.trim();
    _token = body['token'] as String;
    role = (body['user']?['role'] ?? 'viewer').toString();
    final p = await SharedPreferences.getInstance();
    await p.setString('hubUrl', hubUrl);
    await p.setString('email', email);
    await p.setString('role', role);
    await p.setString('token', _token!);
    await _start();
  }

  Future<void> signOut() async {
    _stop();
    _token = null;
    vehicles.clear();
    events.clear();
    watching = null;
    link = LinkState.signedOut;
    final p = await SharedPreferences.getInstance();
    await p.remove('token');
    notifyListeners();
  }

  Future<void> _start() async {
    link = LinkState.connecting;
    notifyListeners();
    try {
      await refreshFleet();
    } catch (_) {
      // WebSocket connect below retries; keep going
    }
    _connectWs();
    _ageTimer ??= Timer.periodic(const Duration(seconds: 1), (_) => notifyListeners());
  }

  void _stop() {
    _pingTimer?.cancel();
    _reconnectTimer?.cancel();
    _ageTimer?.cancel();
    _ageTimer = null;
    _wsSub?.cancel();
    _ws?.sink.close();
    _ws = null;
  }

  // ---------------- REST ----------------
  Map<String, String> get _auth => {'Authorization': 'Bearer $_token', 'Content-Type': 'application/json'};

  String? _detail(http.Response r) {
    try {
      final d = jsonDecode(r.body);
      if (d is Map && d['detail'] != null) return d['detail'].toString();
    } catch (_) {}
    return null;
  }

  Future<dynamic> _get(String path) async {
    final r = await http.get(Uri.parse('$hubUrl$path'), headers: _auth).timeout(const Duration(seconds: 15));
    if (r.statusCode == 401) {
      await signOut();
      throw HubException('Your session expired. Sign in again.');
    }
    if (r.statusCode != 200) throw HubException(_detail(r) ?? 'Request failed (${r.statusCode}).');
    return jsonDecode(r.body);
  }

  Future<dynamic> _post(String path, Map<String, dynamic> body) async {
    final r = await http
        .post(Uri.parse('$hubUrl$path'), headers: _auth, body: jsonEncode(body))
        .timeout(const Duration(seconds: 15));
    if (r.statusCode == 401) {
      await signOut();
      throw HubException('Your session expired. Sign in again.');
    }
    if (r.statusCode != 200) throw HubException(_detail(r) ?? 'Request failed (${r.statusCode}).');
    return jsonDecode(r.body);
  }

  Future<void> refreshFleet() async {
    final list = await _get('/api/v1/vehicles') as List;
    for (final j in list) {
      final v = Vehicle.fromJson(j as Map<String, dynamic>);
      vehicles[v.vid] = vehicles[v.vid]?.mergeSummary(v) ?? v;
    }
    notifyListeners();
  }

  Future<Map<String, dynamic>> diagnostics(String vid, String resource, {String? name, String? path}) async {
    final q = name != null
        ? '?name=${Uri.encodeComponent(name)}&lines=150'
        : (path != null ? '?path=${Uri.encodeComponent(path)}' : '');
    final res = await _get('/api/v1/vehicles/$vid/diag/$resource$q') as Map<String, dynamic>;
    if (res['ok'] != true) throw HubException(res['error']?.toString() ?? 'The vehicle could not answer.');
    return (res['data'] as Map).cast<String, dynamic>();
  }

  Future<List<FleetEvent>> loadEvents(String vid) async {
    final list = await _get('/api/v1/vehicles/$vid/events?limit=50') as List;
    return list.map((e) => FleetEvent.fromRest(vid, e as Map<String, dynamic>)).toList();
  }

  Future<void> otaDecision(String vid, String action, {int? minutes}) =>
      _post('/api/v1/vehicles/$vid/ota', {'action': action, if (minutes != null) 'minutes': minutes});

  Future<void> simScenario(String vid, String scenario) =>
      _post('/api/v1/vehicles/$vid/sim', {'scenario': scenario});

  // ---------------- live WebSocket ----------------
  void _connectWs() {
    _wsSub?.cancel();
    _ws?.sink.close();
    final wsBase = hubUrl.replaceFirst(RegExp(r'^http'), 'ws');
    final uri = Uri.parse('$wsBase/ws?token=${Uri.encodeComponent(_token ?? '')}');
    try {
      _ws = WebSocketChannel.connect(uri);
    } catch (_) {
      _scheduleReconnect();
      return;
    }
    _wsSub = _ws!.stream.listen(_onWs, onError: (_) => _scheduleReconnect(), onDone: _scheduleReconnect);
    _ws!.ready.then((_) {
      link = LinkState.connected;
      _backoff = 1;
      if (watching != null) _send({'op': 'sub', 'vid': watching});
      _pingTimer?.cancel();
      _pingTimer = Timer.periodic(const Duration(seconds: 10),
          (_) => _send({'op': 'ping', 't': DateTime.now().millisecondsSinceEpoch}));
      notifyListeners();
    }).catchError((_) => _scheduleReconnect());
  }

  void _scheduleReconnect() {
    if (_token == null) return;
    _pingTimer?.cancel();
    if (_reconnectTimer?.isActive ?? false) return;
    link = LinkState.reconnecting;
    notifyListeners();
    _reconnectTimer = Timer(Duration(seconds: _backoff), () {
      _backoff = (_backoff * 2).clamp(1, 15);
      _connectWs();
    });
  }

  void _send(Map<String, dynamic> m) {
    try {
      _ws?.sink.add(jsonEncode(m));
    } catch (_) {}
  }

  void watch(String? vid) {
    if (watching != null && watching != vid) _send({'op': 'unsub', 'vid': watching});
    watching = vid;
    speedHistory.clear();
    if (vid != null) _send({'op': 'sub', 'vid': vid});
    notifyListeners();
  }

  void _onWs(dynamic raw) {
    final Map<String, dynamic> m;
    try {
      m = jsonDecode(raw as String) as Map<String, dynamic>;
    } catch (_) {
      return;
    }
    final vid = m['vid'] as String?;
    switch (m['type']) {
      case 'fleet':
        for (final j in (m['vehicles'] as List)) {
          final v = Vehicle.fromJson(j as Map<String, dynamic>);
          vehicles[v.vid] = vehicles[v.vid]?.mergeSummary(v) ?? v;
        }
        break;
      case 'summary':
      case 'snapshot':
        final v = Vehicle.fromJson((m['vehicle'] as Map).cast<String, dynamic>());
        vehicles[v.vid] = vehicles[v.vid]?.mergeSummary(v) ?? v;
        break;
      case 'presence':
        vehicles.putIfAbsent(vid!, () => Vehicle.empty(vid)).presence = m['presence'].toString();
        break;
      case 'live':
        final v = vehicles.putIfAbsent(vid!, () => Vehicle.empty(vid));
        v.applyLive((m['s'] as Map).cast<String, dynamic>(), (m['t'] as Map?)?.cast<String, dynamic>());
        if (vid == watching) {
          speedHistory.add(v.speed);
          if (speedHistory.length > 120) speedHistory.removeAt(0);
        }
        break;
      case 'event':
        final e = FleetEvent.fromWs(m);
        events.insert(0, e);
        if (events.length > 100) events.removeLast();
        final v = vehicles.putIfAbsent(e.vid, () => Vehicle.empty(e.vid));
        if (e.type == 'fault') {
          if (e.state == 'cleared') {
            v.faults.removeWhere((f) => f['code'] == e.code);
          } else {
            v.faults.removeWhere((f) => f['code'] == e.code);
            v.faults.add((m['event'] as Map).cast<String, dynamic>());
          }
        }
        break;
      case 'ota':
        vehicles.putIfAbsent(vid!, () => Vehicle.empty(vid)).ota = OtaState.fromJson((m['ota'] as Map).cast());
        break;
      case 'pong':
        final echo = m['echo'];
        if (echo is int) lastRttMs = DateTime.now().millisecondsSinceEpoch - echo;
        break;
    }
    notifyListeners();
  }

  @override
  void dispose() {
    _stop();
    super.dispose();
  }
}
