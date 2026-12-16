import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../driver_service.dart';
import '../models.dart';
import '../theme.dart';
import 'health_screen.dart' show vehicleReport;

/// Fault codes, part names, raw report and history: for the service team, not the main view.
class TechnicalScreen extends StatefulWidget {
  final String vid;
  const TechnicalScreen({super.key, required this.vid});
  @override
  State<TechnicalScreen> createState() => _TechnicalScreenState();
}

class _TechnicalScreenState extends State<TechnicalScreen> {
  List<(bool, String)>? _report;
  String? _checkError;
  bool _checking = false;

  Future<void> _vehicleCheck() async {
    final s = context.read<DriverService>();
    setState(() {
      _checking = true;
      _checkError = null;
    });
    try {
      final parts = await s.check('components', widget.vid);
      final system = await s.check('system', widget.vid);
      _report = vehicleReport(parts, system);
    } on HubException catch (e) {
      _checkError = e.message;
      _report = null;
    }
    if (mounted) setState(() => _checking = false);
  }

  String _when(DateTime t) {
    final l = t.toLocal();
    String two(int n) => n.toString().padLeft(2, '0');
    return '${l.day}/${l.month}  ${two(l.hour)}:${two(l.minute)}';
  }

  @override
  Widget build(BuildContext context) {
    final s = context.watch<DriverService>();
    final v = s.vehicle;
    final h = v?.health;
    final codes = {for (final i in h?.items ?? <HealthItem>[]) ...i.codes, for (final f in v?.faults ?? []) f['code'].toString()};
    return Scaffold(
      appBar: AppBar(title: const Text('Technical details')),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        const Text('Codes', style: TextStyle(fontWeight: FontWeight.w600)),
        const SizedBox(height: 4),
        Text(codes.isEmpty ? 'None' : codes.join('\n'), style: const TextStyle(color: muted)),
        const SizedBox(height: 16),
        OutlinedButton.icon(
          onPressed: _checking || v == null || !v.online ? null : _vehicleCheck,
          icon: _checking
              ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
              : const Icon(Icons.fact_check_outlined),
          label: Text(v?.online == true ? 'Run vehicle check' : 'Vehicle check needs the vehicle online'),
        ),
        if (_checkError != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(_checkError!, style: const TextStyle(color: bad))),
        if (_report != null)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Card(
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  for (final line in _report!)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 6),
                      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Icon(line.$1 ? Icons.check_circle : Icons.error_outline, size: 18, color: line.$1 ? good : warn),
                        const SizedBox(width: 8),
                        Expanded(child: Text(line.$2)),
                      ]),
                    ),
                ]),
              ),
            ),
          ),
        const SizedBox(height: 16),
        const Text('History', style: TextStyle(fontWeight: FontWeight.w600)),
        const SizedBox(height: 4),
        if (s.events.isEmpty) const Text('Nothing recorded yet.', style: TextStyle(color: muted)),
        for (final e in s.events.take(25))
          ListTile(
            dense: true,
            contentPadding: EdgeInsets.zero,
            leading: Icon(e.state == 'cleared' ? Icons.check_circle_outline : Icons.error_outline,
                color: e.state == 'cleared' ? good : warn),
            title: Text(faultHelp[e.code]?.$1 ?? (e.text.isEmpty ? e.code : e.text)),
            subtitle: Text('${e.code} · ${e.state == 'cleared' ? 'Resolved' : 'Reported'} · ${_when(e.time)}'),
          ),
        if (h != null && h.technical.isNotEmpty) ...[
          const SizedBox(height: 16),
          const Text('Report', style: TextStyle(fontWeight: FontWeight.w600)),
          const SizedBox(height: 4),
          SelectableText(const JsonEncoder.withIndent('  ').convert(h.technical),
              style: const TextStyle(color: muted, fontSize: 12, fontFamily: 'monospace')),
        ],
      ]),
    );
  }
}
