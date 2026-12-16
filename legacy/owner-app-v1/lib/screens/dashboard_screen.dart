import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import '../services/telemetry_service.dart';
import '../widgets/speedometer_gauge.dart';
import '../widgets/battery_soc_bar.dart';
import '../widgets/steering_wheel_dial.dart';
import '../widgets/gear_indicator.dart';
import '../widgets/safety_status_card.dart';
import '../widgets/speed_history_chart.dart';
import 'settings_screen.dart';

class DashboardScreen extends StatelessWidget {
  const DashboardScreen({Key? key}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    return Consumer<TelemetryService>(
      builder: (context, telemetryService, child) {
        final telemetry = telemetryService.currentTelemetry;

        return Scaffold(
          backgroundColor: const Color(0xFF0B0E14),
          appBar: AppBar(
            backgroundColor: const Color(0xFF0B0E14),
            elevation: 0,
            title: Row(
              children: [
                Container(
                  padding: const EdgeInsets.all(6),
                  decoration: BoxDecoration(
                    color: const Color(0xFF131A26),
                    borderRadius: BorderRadius.circular(8),
                    border: Border.all(color: const Color(0xFF00F0FF), width: 1),
                  ),
                  child: const Icon(Icons.electric_car, color: Color(0xFF00F0FF), size: 20),
                ),
                const SizedBox(width: 10),
                Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'ECLIPSE SDV CLUSTER',
                      style: TextStyle(
                        fontSize: 13,
                        fontWeight: FontWeight.w900,
                        letterSpacing: 1.5,
                        color: Colors.white,
                      ),
                    ),
                    Text(
                      telemetryService.statusMessage,
                      style: TextStyle(
                        fontSize: 10,
                        color: telemetryService.status == ConnectionStatus.connected
                            ? const Color(0xFF00FF88)
                            : const Color(0xFFFFB800),
                        fontWeight: FontWeight.w600,
                      ),
                    ),
                  ],
                ),
              ],
            ),
            actions: [
              // Vehicle Dropdown Selector
              Container(
                margin: const EdgeInsets.symmetric(vertical: 10),
                padding: const EdgeInsets.symmetric(horizontal: 10),
                decoration: BoxDecoration(
                  color: const Color(0xFF131A26),
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: const Color(0xFF1F2B3E)),
                ),
                child: DropdownButtonHideUnderline(
                  child: DropdownButton<String>(
                    dropdownColor: const Color(0xFF131A26),
                    value: telemetryService.selectedVehicleId,
                    icon: const Icon(Icons.arrow_drop_down, color: Color(0xFF00F0FF)),
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 12,
                      fontWeight: FontWeight.w700,
                    ),
                    onChanged: (newVehicle) {
                      if (newVehicle != null) {
                        telemetryService.selectVehicle(newVehicle);
                      }
                    },
                    items: telemetryService.availableVehicles.map((v) {
                      return DropdownMenuItem<String>(
                        value: v,
                        child: Text(v),
                      );
                    }).toList(),
                  ),
                ),
              ),
              IconButton(
                icon: const Icon(Icons.settings, color: Colors.white70),
                tooltip: 'Server Settings',
                onPressed: () {
                  Navigator.of(context).push(
                    MaterialPageRoute(builder: (_) => const SettingsScreen()),
                  );
                },
              ),
            ],
          ),
          body: RefreshIndicator(
            color: const Color(0xFF00F0FF),
            backgroundColor: const Color(0xFF131A26),
            onRefresh: () async {
              telemetryService.fetchVehicleList();
              telemetryService.fetchLatestTelemetry();
            },
            child: SingleChildScrollView(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.center,
                children: [
                  // PRND Gear Selector
                  GearIndicator(activeGear: telemetry.gear),
                  const SizedBox(height: 16),

                  // Circular Speedometer Gauge
                  SizedBox(
                    height: 240,
                    child: SpeedometerGauge(speed: telemetry.speed),
                  ),
                  const SizedBox(height: 12),

                  // Battery State of Charge
                  BatterySocBar(soc: telemetry.batterySoc),
                  const SizedBox(height: 12),

                  // Steering Wheel Angle & Safety Dual Column
                  Row(
                    children: [
                      Expanded(
                        child: SteeringWheelDial(angle: telemetry.steeringAngle),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: SafetyStatusCard(
                          driveMode: telemetry.driveMode,
                          emergencyStop: telemetry.emergencyStop,
                          latencyMs: telemetry.latencyMs,
                          connectionStatus: telemetryService.status == ConnectionStatus.connected
                              ? 'LIVE 20Hz'
                              : 'POLLING',
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 12),

                  // Real-time Speed Mini-Graph
                  SpeedHistoryChart(history: telemetryService.speedHistory),
                  const SizedBox(height: 16),
                ],
              ),
            ),
          ),
        );
      },
    );
  }
}
