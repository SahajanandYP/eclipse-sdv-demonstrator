import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../attention.dart';
import '../driver_service.dart';
import '../models.dart';
import '../theme.dart';
import 'lock_section.dart';

class OverviewScreen extends StatelessWidget {
  final Vehicle v;
  final void Function(int tab) goTo;
  const OverviewScreen({super.key, required this.v, required this.goTo});

  String get _lastSeen {
    final age = v.dataAge;
    if (age == null) return 'No data received yet';
    if (age.inSeconds < 5) return 'Updated just now';
    if (age.inMinutes < 1) return 'Updated ${age.inSeconds} s ago';
    if (age.inHours < 1) return 'Updated ${age.inMinutes} min ago';
    return 'Updated ${age.inHours} h ago';
  }

  @override
  Widget build(BuildContext context) {
    final hasData = v.hasReadings;
    final moving = hasData && !v.stale && v.speed > 0.2;
    final status = !v.online
        ? 'Offline'
        : (!hasData ? 'No vehicle data' : (moving ? 'Driving' : (v.gear == 'N' ? 'Standing' : 'In gear')));
    final battery = v.soc.round();
    final batteryColor = battery < 15 ? bad : (battery < 30 ? warn : good);
    final attention = attentionOf(v);
    final otaWaiting = const {'offered', 'restart_required'}.contains(v.ota.state);
    return RefreshIndicator(
      onRefresh: () => context.read<DriverService>().refresh().catchError((_) {}),
      child: ListView(padding: const EdgeInsets.all(16), children: [
        if (v.simulated) const _Notice('These readings are simulated, not from the real vehicle.'),
        if (v.online && v.canSource == 'none') const _Notice('The vehicle is connected but sends no vehicle data.'),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Column(children: [
              Row(mainAxisAlignment: MainAxisAlignment.center, children: [
                Icon(Icons.circle, size: 10, color: v.online ? good : muted),
                const SizedBox(width: 8),
                Text(status, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w600)),
              ]),
              const SizedBox(height: 20),
              SizedBox(
                height: 180,
                width: 180,
                child: Stack(fit: StackFit.expand, children: [
                  CircularProgressIndicator(
                      value: hasData ? battery / 100 : 0,
                      strokeWidth: 12,
                      color: batteryColor,
                      backgroundColor: Colors.white10),
                  Center(
                    child: Column(mainAxisSize: MainAxisSize.min, children: [
                      Text(hasData ? '$battery%' : '—',
                          style: const TextStyle(fontSize: 44, fontWeight: FontWeight.w700)),
                      const Text('Battery', style: TextStyle(color: muted)),
                    ]),
                  ),
                ]),
              ),
              const SizedBox(height: 20),
              Text(_lastSeen, style: TextStyle(color: v.stale ? warn : muted)),
            ]),
          ),
        ),
        LockSection(v: v),
        if (otaWaiting) ...[
          const SizedBox(height: 12),
          Card(
            child: ListTile(
              leading: const Icon(Icons.system_update_alt, color: accent),
              title: Text(v.ota.state == 'offered' ? 'A software update is ready' : 'Restart to finish your update'),
              subtitle: const Text('You decide when it happens'),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => goTo(3),
            ),
          ),
        ],
        const SizedBox(height: 12),
        Card(
          child: ListTile(
            leading: Icon(attention.isEmpty ? Icons.check_circle : Icons.warning_amber_rounded,
                color: attention.isEmpty ? good : (attention.any((a) => a.critical) ? bad : warn)),
            title: Text(attention.isEmpty
                ? (v.online ? (v.health?.headline.isNotEmpty == true ? v.health!.headline : 'No problems reported') : 'No current information')
                : attention.first.title),
            subtitle: attention.length > 1 ? Text('and ${attention.length - 1} more') : null,
            trailing: const Icon(Icons.chevron_right),
            onTap: () => goTo(2),
          ),
        ),
        const SizedBox(height: 12),
        Row(children: [
          _Stat('Speed', hasData ? '${v.speed.toStringAsFixed(1)} km/h' : '—', Icons.speed),
          const SizedBox(width: 12),
          _Stat('Gear', hasData ? v.gear : '—', Icons.settings_input_component),
          const SizedBox(width: 12),
          _Stat('Software', v.swVersion == '?' || v.swVersion == 'unknown' ? '—' : v.swVersion, Icons.memory),
        ]),
      ]),
    );
  }
}

class _Notice extends StatelessWidget {
  final String text;
  const _Notice(this.text);
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 12),
        child: Row(children: [
          const Icon(Icons.info_outline, color: warn, size: 18),
          const SizedBox(width: 8),
          Expanded(child: Text(text, style: const TextStyle(color: warn))),
        ]),
      );
}

class _Stat extends StatelessWidget {
  final String label, value;
  final IconData icon;
  const _Stat(this.label, this.value, this.icon);
  @override
  Widget build(BuildContext context) => Expanded(
        child: Card(
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 14, horizontal: 6),
            child: Column(children: [
              Icon(icon, color: muted, size: 20),
              const SizedBox(height: 6),
              FittedBox(child: Text(value, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w600))),
              Text(label, style: const TextStyle(color: muted, fontSize: 12)),
            ]),
          ),
        ),
      );
}
