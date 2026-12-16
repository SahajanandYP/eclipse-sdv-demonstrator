// Data models matching sdv-platform/docs/CONTRACT.md.

double? _d(dynamic v) => v is num ? v.toDouble() : null;

const vssSpeed = 'Vehicle.Speed';
const vssSoc = 'Vehicle.Powertrain.TractionBattery.StateOfCharge.Current';
const vssGear = 'Vehicle.Powertrain.Transmission.CurrentGear';
const vssSteer = 'Vehicle.Chassis.SteeringWheel.Angle';
const vssThrottle = 'Vehicle.OBD.ThrottlePosition';
const vssBrake = 'Vehicle.Chassis.Brake.PedalPosition';

class OtaModule {
  final String type, name, version;
  final int size;
  OtaModule(this.type, this.name, this.version, this.size);
  factory OtaModule.fromJson(Map<String, dynamic> j) => OtaModule(
      j['type']?.toString() ?? 'app', j['name']?.toString() ?? '', j['version']?.toString() ?? '',
      (j['size'] as num?)?.toInt() ?? 0);
}

class OtaState {
  final String state;
  final String osVersion;
  final Map<String, String> apps;
  final String? offerName;
  final List<OtaModule> modules;
  final bool needsRestart;
  final bool mandatory;
  final double progress;
  final DateTime? snoozedUntil;
  final String? blockedReason;
  final String message;

  OtaState({
    this.state = 'idle',
    this.osVersion = '?',
    this.apps = const {},
    this.offerName,
    this.modules = const [],
    this.needsRestart = false,
    this.mandatory = false,
    this.progress = 0,
    this.snoozedUntil,
    this.blockedReason,
    this.message = '',
  });

  factory OtaState.fromJson(Map<String, dynamic> j) {
    final cur = (j['current'] as Map?)?.cast<String, dynamic>() ?? {};
    final offer = (j['offer'] as Map?)?.cast<String, dynamic>();
    final snooze = j['snoozed_until'];
    return OtaState(
      state: j['state']?.toString() ?? 'idle',
      osVersion: cur['os']?.toString() ?? '?',
      apps: ((cur['apps'] as Map?) ?? {}).map((k, v) => MapEntry(k.toString(), v.toString())),
      offerName: offer?['name']?.toString(),
      modules: ((offer?['modules'] as List?) ?? [])
          .map((m) => OtaModule.fromJson((m as Map).cast<String, dynamic>()))
          .toList(),
      needsRestart: offer?['needs_restart'] == true,
      mandatory: offer?['mandatory'] == true,
      progress: _d(j['progress']) ?? 0,
      snoozedUntil: snooze is num ? DateTime.fromMillisecondsSinceEpoch(snooze.toInt()) : null,
      blockedReason: j['blocked_reason']?.toString(),
      message: j['message']?.toString() ?? '',
    );
  }
}

class Vehicle {
  final String vid;
  String presence;
  Map<String, dynamic> meta;
  final Map<String, dynamic> live;
  DateTime? liveAt;
  int? latencyMs;
  List<Map<String, dynamic>> faults;
  OtaState ota;

  Vehicle({
    required this.vid,
    this.presence = 'unknown',
    Map<String, dynamic>? meta,
    Map<String, dynamic>? live,
    this.liveAt,
    this.latencyMs,
    List<Map<String, dynamic>>? faults,
    OtaState? ota,
  })  : meta = meta ?? {},
        live = live ?? {},
        faults = faults ?? [],
        ota = ota ?? OtaState();

  factory Vehicle.empty(String vid) => Vehicle(vid: vid);

  factory Vehicle.fromJson(Map<String, dynamic> j) {
    final v = Vehicle(
      vid: j['vid'].toString(),
      presence: j['presence']?.toString() ?? 'unknown',
      meta: (j['meta'] as Map?)?.cast<String, dynamic>() ?? {},
      latencyMs: (j['latency_ms'] as num?)?.toInt(),
      faults: ((j['faults'] as List?) ?? []).map((f) => (f as Map).cast<String, dynamic>()).toList(),
      ota: (j['ota'] is Map && (j['ota'] as Map).isNotEmpty)
          ? OtaState.fromJson((j['ota'] as Map).cast<String, dynamic>())
          : OtaState(),
    );
    final s = (j['summary'] as Map?)?.cast<String, dynamic>() ?? {};
    if (s['speed'] != null) v.live[vssSpeed] = s['speed'];
    if (s['soc'] != null) v.live[vssSoc] = s['soc'];
    if (s['gear'] != null) v.live[vssGear] = s['gear'];
    if (s['steer'] != null) v.live[vssSteer] = s['steer'];
    if (s['can_source'] != null) v.meta['can_source'] = s['can_source'];
    if (j['live'] is Map) v.live.addAll((j['live'] as Map).cast<String, dynamic>());
    final age = j['age_ms'];
    if (age is num) v.liveAt = DateTime.now().subtract(Duration(milliseconds: age.toInt()));
    return v;
  }

  /// Keeps fresher live values already received over the WebSocket.
  Vehicle mergeSummary(Vehicle other) {
    presence = other.presence;
    meta = {...meta, ...other.meta};
    faults = other.faults;
    if (other.ota.state != 'idle' || ota.state == 'idle') ota = other.ota;
    latencyMs = other.latencyMs ?? latencyMs;
    if (liveAt == null || (other.liveAt != null && other.liveAt!.isAfter(liveAt!))) {
      live.addAll(other.live);
      liveAt = other.liveAt ?? liveAt;
    }
    return this;
  }

  void applyLive(Map<String, dynamic> signals, Map<String, dynamic>? t) {
    live.addAll(signals);
    liveAt = DateTime.now();
    final can = t?['can'], hub = t?['hub'];
    if (can is num && hub is num) latencyMs = (hub - can).toInt();
  }

  bool get online => presence == 'online';
  double get speed => _d(live[vssSpeed]) ?? 0;
  double get soc => _d(live[vssSoc]) ?? 0;
  double get steer => _d(live[vssSteer]) ?? 0;
  double get throttle => _d(live[vssThrottle]) ?? 0;
  double get brake => _d(live[vssBrake]) ?? 0;
  String get gear {
    final g = live[vssGear];
    if (g is! num) return 'P';
    return g > 0 ? 'D' : (g < 0 ? 'R' : 'P');
  }

  String get canSource => (meta['can_source'] ?? 'none').toString();
  String get swVersion => (meta['sw_version'] ?? ota.osVersion).toString();
  Duration? get dataAge => liveAt == null ? null : DateTime.now().difference(liveAt!);
  bool get stale => dataAge == null || dataAge!.inMilliseconds > 2000;
}

class FleetEvent {
  final String vid, type, code, severity, state, text;
  final DateTime time;
  FleetEvent(this.vid, this.type, this.code, this.severity, this.state, this.text, this.time);

  factory FleetEvent.fromWs(Map<String, dynamic> m) {
    final e = (m['event'] as Map?)?.cast<String, dynamic>() ?? {};
    final t = e['t'];
    return FleetEvent(
      m['vid'].toString(),
      m['event_type']?.toString() ?? 'event',
      e['code']?.toString() ?? '',
      e['severity']?.toString() ?? 'info',
      e['state']?.toString() ?? '',
      e['text']?.toString() ?? '',
      t is num ? DateTime.fromMillisecondsSinceEpoch(t.toInt()) : DateTime.now(),
    );
  }

  factory FleetEvent.fromRest(String vid, Map<String, dynamic> e) => FleetEvent(
      vid,
      e['type']?.toString() ?? 'event',
      e['code']?.toString() ?? '',
      e['severity']?.toString() ?? 'info',
      e['state']?.toString() ?? '',
      e['text']?.toString() ?? '',
      DateTime.tryParse(e['ts']?.toString() ?? '')?.toLocal() ?? DateTime.now());
}
