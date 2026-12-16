// Data models matching sdv-platform/docs/CONTRACT.md.

double? _d(dynamic v) => v is num ? v.toDouble() : null;

const vssSpeed = 'Vehicle.Speed';
const vssSoc = 'Vehicle.Powertrain.TractionBattery.StateOfCharge.Current';
const vssGear = 'Vehicle.Powertrain.Transmission.CurrentGear';
const vssSteer = 'Vehicle.Chassis.SteeringWheel.Angle';
const vssThrottle = 'Vehicle.OBD.ThrottlePosition';
const vssBrake = 'Vehicle.Chassis.Brake.PedalPosition';
const vssPark = 'Vehicle.Chassis.ParkingBrake.IsEngaged';

/// One line of the plain-language health report.
class HealthItem {
  final String title, text, level, action; // level: ok, info, warn, bad
  final List<String> codes;
  HealthItem(this.title, this.text, this.level, this.action, this.codes);
  factory HealthItem.fromJson(Map<String, dynamic> j) {
    final a = j['action'];
    return HealthItem(
      j['title']?.toString() ?? '',
      j['text']?.toString() ?? '',
      j['level']?.toString() ?? 'info',
      a is Map ? (a['text'] ?? a['label'] ?? '').toString() : (a?.toString() ?? ''),
      ((j['codes'] as List?) ?? []).map((c) => c.toString()).toList(),
    );
  }
  bool get needsAttention => level == 'warn' || level == 'bad';
}

/// GET /vehicles/{vid}/health: the status banner and the items under it.
class HealthReport {
  final String status, headline, summary, aiState, source; // status: ok, attention, problem, offline
  final List<HealthItem> items;
  final Map<String, dynamic> technical;
  HealthReport(this.status, this.headline, this.summary, this.aiState, this.source, this.items, this.technical);
  factory HealthReport.fromJson(Map<String, dynamic> j) => HealthReport(
        j['status']?.toString() ?? 'ok',
        j['headline']?.toString() ?? '',
        j['summary']?.toString() ?? '',
        j['ai_state']?.toString() ?? '',
        j['source']?.toString() ?? 'rules',
        ((j['items'] as List?) ?? []).map((i) => HealthItem.fromJson((i as Map).cast<String, dynamic>())).toList(),
        ((j['technical'] as Map?) ?? {}).cast<String, dynamic>(),
      );
  bool get pending => aiState == 'pending';
  bool get isAi => source == 'ai';
}

/// Drive-by-wire state reported by the vehicle (null when the vehicle sends none).
class DbwState {
  final String mode; // auto or manual
  final bool seqRunning, estop, llcStop, interlock, brakeApplied;
  DbwState(this.mode, this.seqRunning, this.estop, this.llcStop, this.interlock, this.brakeApplied);
  factory DbwState.fromJson(Map<String, dynamic> j) => DbwState(j['mode']?.toString() ?? '', j['seq_running'] == true,
      j['estop'] == true, j['llc_stop'] == true, j['interlock'] == true, j['brake_applied'] == true);
  bool get auto => mode == 'auto';
}

/// Lock state as the VEHICLE confirmed it (never the app's own request).
class VehicleLock {
  final bool? locked; // null: the vehicle has not confirmed a state
  final bool ok;
  final String? reason;
  VehicleLock(this.locked, this.ok, this.reason);
  factory VehicleLock.fromJson(Map<String, dynamic> j) =>
      VehicleLock(j['locked'] is bool ? j['locked'] as bool : null, j['ok'] != false, j['reason']?.toString());
}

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
  List<Map<String, dynamic>> hubFaults; // what the hub remembers (empty again after it restarts)
  List<Map<String, dynamic>> vehicleFaults = []; // what the vehicle itself last reported as active
  String? summaryCanSource;
  HealthReport? health;
  DbwState? dbw;
  VehicleLock? lock;
  bool lockAvailable = false;
  bool hasLockFields = false; // the hub sends the lock interface at all
  OtaState ota;

  Vehicle({
    required this.vid,
    this.presence = 'unknown',
    Map<String, dynamic>? meta,
    Map<String, dynamic>? live,
    this.liveAt,
    this.latencyMs,
    List<Map<String, dynamic>>? hubFaults,
    OtaState? ota,
  })  : meta = meta ?? {},
        live = live ?? {},
        hubFaults = hubFaults ?? [],
        ota = ota ?? OtaState();

  factory Vehicle.empty(String vid) => Vehicle(vid: vid);

  factory Vehicle.fromJson(Map<String, dynamic> j) {
    final v = Vehicle(
      vid: j['vid'].toString(),
      presence: j['presence']?.toString() ?? 'unknown',
      meta: (j['meta'] as Map?)?.cast<String, dynamic>() ?? {},
      latencyMs: (j['latency_ms'] as num?)?.toInt(),
      hubFaults: ((j['faults'] as List?) ?? []).map((f) => (f as Map).cast<String, dynamic>()).toList(),
      ota: (j['ota'] is Map && (j['ota'] as Map).isNotEmpty)
          ? OtaState.fromJson((j['ota'] as Map).cast<String, dynamic>())
          : OtaState(),
    );
    if (j.containsKey('dbw') || j.containsKey('lock') || j.containsKey('lock_available')) {
      v.hasLockFields = true;
      v.dbw = j['dbw'] is Map ? DbwState.fromJson((j['dbw'] as Map).cast<String, dynamic>()) : null;
      v.lock = j['lock'] is Map ? VehicleLock.fromJson((j['lock'] as Map).cast<String, dynamic>()) : null;
      v.lockAvailable = j['lock_available'] == true;
    }
    final s = (j['summary'] as Map?)?.cast<String, dynamic>() ?? {};
    if (s['speed'] != null) v.live[vssSpeed] = s['speed'];
    if (s['soc'] != null) v.live[vssSoc] = s['soc'];
    if (s['gear'] != null) v.live[vssGear] = s['gear'];
    if (s['steer'] != null) v.live[vssSteer] = s['steer'];
    if (s['park_brake'] != null) v.live[vssPark] = s['park_brake'];
    v.summaryCanSource = s['can_source']?.toString();
    if (j['live'] is Map) v.live.addAll((j['live'] as Map).cast<String, dynamic>());
    final age = j['age_ms'];
    if (age is num) v.liveAt = DateTime.now().subtract(Duration(milliseconds: age.toInt()));
    return v;
  }

  /// Keeps fresher live values already received over the WebSocket.
  Vehicle mergeSummary(Vehicle other) {
    presence = other.presence;
    meta = {...meta, ...other.meta};
    hubFaults = other.hubFaults;
    if (other.hasLockFields) {
      hasLockFields = true;
      dbw = other.dbw;
      lock = other.lock;
      lockAvailable = other.lockAvailable;
    }
    summaryCanSource = other.summaryCanSource ?? summaryCanSource;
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

  /// Active faults from the hub and from the vehicle, one entry per code.
  List<Map<String, dynamic>> get faults =>
      {for (final f in [...vehicleFaults, ...hubFaults]) f['code']: f}.values.toList();

  void applyFaultEvent(String code, bool cleared, Map<String, dynamic> event) {
    hubFaults.removeWhere((f) => f['code'] == code);
    vehicleFaults.removeWhere((f) => f['code'] == code);
    if (!cleared) hubFaults.add(event);
  }

  bool get online => presence == 'online';
  double get speed => _d(live[vssSpeed]) ?? 0;
  double get soc => _d(live[vssSoc]) ?? 0;
  double get steer => _d(live[vssSteer]) ?? 0;
  double get throttle => _d(live[vssThrottle]) ?? 0;
  double get brake => _d(live[vssBrake]) ?? 0;
  String get gear {
    final g = live[vssGear];
    if (g is! num) return 'N';
    return g > 0 ? 'D' : (g < 0 ? 'R' : 'N'); // hub: -1 reverse, 0 neutral, 1 forward
  }

  /// The real vehicle's brake is released (0) or applied (100), not a progressive pedal.
  bool? get brakeApplied => live[vssBrake] is num ? brake >= 50 : null;

  /// Parking brake: null = unknown.
  bool? get parkBrake {
    final p = live[vssPark];
    return p is bool ? p : (p is num ? p != 0 : null);
  }

  String get canSource => (summaryCanSource ?? meta['can_source'] ?? 'none').toString();

  /// The installed system version: the update report first, '?' when nothing knows it.
  String get swVersion => [ota.osVersion, '${meta['sw_version'] ?? '?'}']
      .firstWhere((s) => s != '?' && s != 'unknown', orElse: () => '?');
  Duration? get dataAge => liveAt == null ? null : DateTime.now().difference(liveAt!);
  bool get stale => dataAge == null || dataAge!.inMilliseconds > 5000;

  /// False when the vehicle reports no CAN data: readings must not be shown as zeros.
  bool get hasReadings => liveAt != null && canSource != 'none';
  bool get simulated => canSource == 'sim';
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
