import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../driver_service.dart';
import '../models.dart';
import '../theme.dart';
import '../widgets/battery_soc_bar.dart';
import '../widgets/gear_indicator.dart';
import '../widgets/speed_history_chart.dart';
import '../widgets/speedometer_gauge.dart';
import '../widgets/steering_wheel_dial.dart';

class LiveScreen extends StatelessWidget {
  final Vehicle v;
  const LiveScreen({super.key, required this.v});

  @override
  Widget build(BuildContext context) {
    final history = context.watch<DriverService>().speedHistory;
    if (!v.hasReadings) {
      return const Center(
        child: Padding(
          padding: EdgeInsets.all(32),
          child: Text('No live readings from the vehicle right now.', textAlign: TextAlign.center, style: TextStyle(color: muted)),
        ),
      );
    }
    return ListView(padding: const EdgeInsets.all(16), children: [
      if (v.simulated)
        const Padding(
          padding: EdgeInsets.only(bottom: 12),
          child: Text('Simulated readings, not from the real vehicle.', style: TextStyle(color: warn)),
        ),
      if (v.stale || !v.online)
        const Padding(
          padding: EdgeInsets.only(bottom: 12),
          child: Text('Live data is paused. The readings below are the last ones received.',
              style: TextStyle(color: warn)),
        ),
      Opacity(
        opacity: v.stale || !v.online ? 0.45 : 1,
        child: Column(children: [
          SizedBox(height: 240, child: SpeedometerGauge(speed: v.speed, maxSpeed: 20)),
          const SizedBox(height: 12),
          GearIndicator(activeGear: v.gear),
          const SizedBox(height: 16),
          // Full width each: side by side they do not fit a phone screen.
          BatterySocBar(soc: v.soc),
          const SizedBox(height: 12),
          SteeringWheelDial(angle: v.steer),
          const SizedBox(height: 12),
          if (v.canSource != 'pcan')
            Row(children: [
              Expanded(child: _Pedal(label: 'Accelerator', value: v.throttle)),
              const SizedBox(width: 12),
              Expanded(child: _Pedal(label: 'Brake', value: v.brake)),
            ])
          else
            // the real vehicle's brake is on or off; its accelerator is not available
            Card(
              child: ListTile(
                leading: Icon(Icons.do_not_step, color: v.brakeApplied == true ? warn : muted),
                title: Text('Brake: ${v.brakeApplied == null ? '–' : (v.brakeApplied! ? 'Applied' : 'Released')}'),
              ),
            ),
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text('Parking brake: ${v.parkBrake == null ? '–' : (v.parkBrake! ? 'On' : 'Off')}',
                style: const TextStyle(color: muted, fontSize: 13)),
          ),
          const SizedBox(height: 12),
          SizedBox(height: 160, child: SpeedHistoryChart(history: List.of(history), maxSpeed: 20)),
        ]),
      ),
    ]);
  }
}

class _Pedal extends StatelessWidget {
  final String label;
  final double value;
  const _Pedal({required this.label, required this.value});
  @override
  Widget build(BuildContext context) => Card(
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('$label  ${value.toStringAsFixed(0)} %', style: const TextStyle(color: muted)),
            const SizedBox(height: 8),
            LinearProgressIndicator(
                value: (value / 100).clamp(0.0, 1.0), minHeight: 6, backgroundColor: Colors.white12),
          ]),
        ),
      );
}
