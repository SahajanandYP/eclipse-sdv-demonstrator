import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../attention.dart';
import '../driver_service.dart';
import '../models.dart';
import '../theme.dart';
import 'technical_screen.dart';

/// Plain-language health: a banner, one summary and a few items. No codes or raw names here.
class HealthScreen extends StatefulWidget {
  final Vehicle v;
  const HealthScreen({super.key, required this.v});
  @override
  State<HealthScreen> createState() => _HealthScreenState();
}

class _HealthScreenState extends State<HealthScreen> {
  Timer? _timer;
  int _ticks = 0; // 5 s steps
  DateTime? _pendingSince;

  @override
  void initState() {
    super.initState();
    _timer = Timer.periodic(const Duration(seconds: 5), (_) => _tick());
  }

  /// While the AI summary is being written ask every 5 s for about a minute, then every 45 s.
  void _tick() {
    final s = context.read<DriverService>();
    final h = widget.v.health;
    _ticks++;
    if (h?.pending == true) {
      _pendingSince ??= DateTime.now();
      if (DateTime.now().difference(_pendingSince!) < const Duration(seconds: 65) || _ticks % 9 == 0) {
        s.loadHealth(widget.v.vid);
      }
    } else {
      _pendingSince = null;
      if (_ticks % 9 == 0) s.loadHealth(widget.v.vid);
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  (Color, IconData) _banner(String status) => switch (status) {
        'ok' => (good, Icons.check_circle),
        'attention' => (warn, Icons.warning_amber_rounded),
        'problem' => (bad, Icons.error),
        _ => (muted, Icons.cloud_off),
      };

  (Color, IconData) _level(String level) => switch (level) {
        'ok' => (good, Icons.check_circle_outline),
        'warn' => (warn, Icons.warning_amber_rounded),
        'bad' => (bad, Icons.error_outline),
        _ => (accent, Icons.info_outline),
      };

  @override
  Widget build(BuildContext context) {
    final v = widget.v;
    final s = context.read<DriverService>();
    final h = v.health;
    final attention = attentionOf(v);
    final status = h?.status ?? (!v.online ? 'offline' : (attention.isEmpty ? 'ok' : 'attention'));
    final (color, icon) = _banner(status);
    final headline = h?.headline.isNotEmpty == true
        ? h!.headline
        : (!v.online ? 'Your vehicle is offline.' : (attention.isEmpty ? 'Everything looks fine' : 'Needs attention'));
    return RefreshIndicator(
      onRefresh: () => s.loadHealth(v.vid),
      child: ListView(padding: const EdgeInsets.all(16), children: [
        Container(
          padding: const EdgeInsets.all(16),
          decoration: BoxDecoration(
            color: color.withValues(alpha: 0.14),
            border: Border.all(color: color.withValues(alpha: 0.6)),
            borderRadius: BorderRadius.circular(12),
          ),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Icon(icon, color: color, size: 28),
            const SizedBox(width: 12),
            Expanded(child: Text(headline, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w600))),
          ]),
        ),
        if (h != null) ...[
          const SizedBox(height: 12),
          if (h.pending)
            const Row(children: [
              SizedBox(width: 14, height: 14, child: CircularProgressIndicator(strokeWidth: 2)),
              SizedBox(width: 8),
              Text('Writing summary…', style: TextStyle(color: muted)),
            ])
          else
            Align(
              alignment: Alignment.centerLeft,
              child: Chip(
                visualDensity: VisualDensity.compact,
                label: Text(h.isAi ? 'AI summary' : 'Basic summary', style: const TextStyle(fontSize: 12)),
              ),
            ),
          if (h.summary.isNotEmpty && h.summary != h.headline)
            Padding(padding: const EdgeInsets.only(top: 8), child: Text(h.summary)),
          const SizedBox(height: 12),
          for (final i in h.items)
            Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: Card(
                child: ListTile(
                  leading: Icon(_level(i.level).$2, color: _level(i.level).$1),
                  title: Text(i.title),
                  subtitle: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    if (i.text.isNotEmpty) Text(i.text),
                    if (i.action.isNotEmpty)
                      Padding(
                        padding: const EdgeInsets.only(top: 6),
                        child: Text(i.action, style: const TextStyle(color: accent)),
                      ),
                  ]),
                  isThreeLine: i.text.isNotEmpty && i.action.isNotEmpty,
                ),
              ),
            ),
        ] else
          // report not here yet: the fault table gives a basic answer meanwhile
          for (final a in attention)
            Padding(
              padding: const EdgeInsets.only(top: 8),
              child: Card(
                child: ListTile(
                  leading: Icon(Icons.warning_amber_rounded, color: a.critical ? bad : warn),
                  title: Text(a.title),
                  subtitle: Text(a.help),
                ),
              ),
            ),
        const SizedBox(height: 12),
        TextButton.icon(
          onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => TechnicalScreen(vid: v.vid))),
          icon: const Icon(Icons.build_outlined, size: 18),
          label: const Text('Technical details'),
        ),
      ]),
    );
  }
}

/// Turns the vehicle's component and system answers into short pass/attention lines.
List<(bool, String)> vehicleReport(Map<String, dynamic> parts, Map<String, dynamic> system) {
  final lines = <(bool, String)>[];
  void group(String key, String label, String okState) {
    var all = (parts[key] as Map?) ?? {};
    final apps = parts['apps'];
    if (key == 'containers' && apps != null) {
      // only our apps and the data broker: the image also ships stopped example containers
      final names = {
        'databroker',
        if (apps is Map) ...apps.keys,
        if (apps is List)
          for (final a in apps) a is Map ? a['name'] : a,
      };
      all = Map.fromEntries(all.entries.where((e) => names.contains(e.key)));
    }
    if (all.isEmpty) return;
    final down = all.entries.where((e) => e.value.toString().toLowerCase() != okState).map((e) => e.key).toList();
    lines.add((down.isEmpty, down.isEmpty ? 'All ${all.length} $label running' : '${down.length} of ${all.length} $label not running: ${down.join(', ')}'));
  }

  group('services', 'system services', 'active');
  group('containers', 'vehicle apps', 'running');
  final free = system['data_free_mb'], total = system['data_total_mb'];
  if (free is num && total is num && total > 0) {
    lines.add((free / total > 0.1, 'Storage: ${(free / 1024).toStringAsFixed(1)} GB free of ${(total / 1024).toStringAsFixed(1)} GB'));
  }
  final up = system['uptime_s'];
  if (up is num) lines.add((true, 'Running for ${up ~/ 3600} h ${(up % 3600) ~/ 60} min'));
  final os = parts['os_version'];
  if (os != null && os != 'unknown') lines.add((true, 'Vehicle system $os'));
  if (lines.isEmpty) lines.add((false, 'The vehicle sent no details.'));
  return lines;
}
