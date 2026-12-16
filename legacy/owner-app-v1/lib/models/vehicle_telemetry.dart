class VehicleTelemetry {
  final String vehicleId;
  final double speed;
  final double batterySoc;
  final double steeringAngle;
  final String gear;
  final String driveMode;
  final bool emergencyStop;
  final DateTime timestamp;
  final int latencyMs;

  VehicleTelemetry({
    required this.vehicleId,
    required this.speed,
    required this.batterySoc,
    required this.steeringAngle,
    required this.gear,
    required this.driveMode,
    required this.emergencyStop,
    required this.timestamp,
    this.latencyMs = 0,
  });

  factory VehicleTelemetry.fromJson(Map<String, dynamic> json, {int? calculatedLatency}) {
    // Parse speed
    double spd = 0.0;
    if (json.containsKey('speed_kmh')) {
      spd = (json['speed_kmh'] as num).toDouble();
    } else if (json.containsKey('speed')) {
      spd = (json['speed'] as num).toDouble();
    }

    // Parse Battery SoC
    double soc = 0.0;
    if (json.containsKey('battery_soc')) {
      soc = (json['battery_soc'] as num).toDouble();
    } else if (json.containsKey('battery')) {
      soc = (json['battery'] as num).toDouble();
    }

    // Parse Steering Angle
    double steering = 0.0;
    if (json.containsKey('steering_angle')) {
      steering = (json['steering_angle'] as num).toDouble();
    }

    // Parse Gear
    String g = 'P';
    if (json.containsKey('gear')) {
      g = json['gear'].toString();
    } else if (json.containsKey('drive_mode')) {
      String dm = json['drive_mode'].toString().toUpperCase();
      if (dm.contains('PARK')) g = 'P';
      else if (dm.contains('REV')) g = 'R';
      else if (dm.contains('NEUT')) g = 'N';
      else if (dm.contains('DRIVE')) g = 'D';
    }

    // Parse Drive mode
    String mode = json['drive_mode']?.toString() ?? 'Manual';

    // Parse emergency stop
    bool eStop = false;
    if (json.containsKey('emergency_stop')) {
      eStop = json['emergency_stop'] == true;
    }

    // Parse timestamp
    DateTime ts = DateTime.now();
    if (json.containsKey('timestamp')) {
      try {
        ts = DateTime.parse(json['timestamp']);
      } catch (_) {}
    } else if (json.containsKey('last_updated')) {
      try {
        ts = DateTime.parse(json['last_updated']);
      } catch (_) {}
    }

    int lat = calculatedLatency ?? (DateTime.now().difference(ts).inMilliseconds.abs());

    return VehicleTelemetry(
      vehicleId: json['vehicle_id']?.toString() ?? 'APM-DBW-01',
      speed: spd,
      batterySoc: soc.clamp(0.0, 100.0),
      steeringAngle: steering.clamp(-500.0, 500.0),
      gear: g,
      driveMode: mode,
      emergencyStop: eStop,
      timestamp: ts,
      latencyMs: lat.clamp(0, 9999),
    );
  }

  factory VehicleTelemetry.empty(String vehicleId) {
    return VehicleTelemetry(
      vehicleId: vehicleId,
      speed: 0.0,
      batterySoc: 100.0,
      steeringAngle: 0.0,
      gear: 'P',
      driveMode: 'Standby',
      emergencyStop: false,
      timestamp: DateTime.now(),
      latencyMs: 0,
    );
  }
}
