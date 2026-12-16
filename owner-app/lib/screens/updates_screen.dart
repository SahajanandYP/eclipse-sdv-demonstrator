import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../driver_service.dart';
import '../models.dart';
import '../theme.dart';

/// Software updates: the driver decides when anything is installed or restarted.
class UpdatesScreen extends StatefulWidget {
  final Vehicle v;
  const UpdatesScreen({super.key, required this.v});
  @override
  State<UpdatesScreen> createState() => _UpdatesScreenState();
}

class _UpdatesScreenState extends State<UpdatesScreen> {
  String? _note;
  bool _failed = false, _busy = false;

  Future<void> _decide(String action, String done, {int? minutes}) async {
    setState(() {
      _busy = true;
      _note = null;
    });
    try {
      await context.read<DriverService>().updateDecision(action, minutes: minutes);
      _note = done;
      _failed = false;
    } on HubException catch (e) {
      _note = e.message;
      _failed = true;
    }
    if (mounted) setState(() => _busy = false);
  }

  Future<void> _confirmRestart() async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (c) => AlertDialog(
        title: const Text('Restart the vehicle now?'),
        content: const Text('It must stay parked. The vehicle is unavailable for a few minutes while it restarts.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('Not now')),
          FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('Restart')),
        ],
      ),
    );
    if (yes == true) await _decide('restart_now', 'Request sent. The vehicle restarts only if conditions allow');
  }

  static const _needs = 'It needs Neutral, standstill, vehicle data and enough battery.';

  String _size(int b) => b > 1 << 20 ? '${(b / (1 << 20)).toStringAsFixed(0)} MB' : '${(b / 1024).ceil()} KB';

  @override
  Widget build(BuildContext context) {
    final v = widget.v;
    final o = v.ota;
    final s = o.state;
    final (title, detail) = switch (s) {
      'idle' => ('Your vehicle is up to date', ''),
      'downloading' => ('Downloading an update', 'You can keep using the vehicle.'),
      'offered' => ('An update is ready', 'Nothing is installed until you say so.'),
      'waiting_conditions' => ('Waiting to install', _needs),
      'installing' => ('Installing', 'Keep the vehicle powered on.'),
      'restart_required' => ('Restart to finish', 'The new version starts after a restart you choose.'),
      'verifying' => ('Restarting and checking', 'The vehicle is making sure the new version works.'),
      'success' => ('Update complete', ''),
      'failed' => ('The update did not install', 'Your previous version is still in use.'),
      'rolled_back' => ('Your previous version was restored', 'The new version did not pass its checks.'),
      _ => (s, ''),
    };
    return ListView(padding: const EdgeInsets.all(16), children: [
      Text(title, style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w600)),
      if (detail.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 4), child: Text(detail)),
      if (o.blockedReason != null && !const {'idle', 'success'}.contains(s))
        Padding(padding: const EdgeInsets.only(top: 8), child: Text(o.blockedReason!, style: const TextStyle(color: warn))),
      if (s == 'restart_required' && o.message.isNotEmpty && o.message != o.blockedReason)
        Padding(padding: const EdgeInsets.only(top: 8), child: Text(o.message, style: const TextStyle(color: muted))),
      if (s == 'offered' && o.snoozedUntil != null)
        Padding(
          padding: const EdgeInsets.only(top: 8),
          child: Text('We will remind you at ${TimeOfDay.fromDateTime(o.snoozedUntil!).format(context)}.',
              style: const TextStyle(color: muted)),
        ),
      if (s == 'downloading') ...[
        const SizedBox(height: 16),
        LinearProgressIndicator(value: o.progress > 0 ? o.progress : null),
      ],
      if (s == 'installing' || s == 'verifying') const Padding(padding: EdgeInsets.only(top: 16), child: LinearProgressIndicator()),
      if (o.modules.isNotEmpty && !const {'idle', 'success'}.contains(s)) ...[
        const SizedBox(height: 16),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              for (final m in o.modules)
                Padding(
                  padding: const EdgeInsets.only(bottom: 4),
                  child: Text('${m.type == 'os' ? 'Vehicle system' : 'App: ${m.name}'} ${m.version}'
                      '${m.size > 0 ? ' · ${_size(m.size)}' : ''}'),
                ),
              Text(o.needsRestart ? 'Needs a restart, at a time you choose' : 'No restart needed',
                  style: const TextStyle(color: muted)),
              if (o.mandatory) const Text('Required update', style: TextStyle(color: warn)),
            ]),
          ),
        ),
      ],
      const SizedBox(height: 16),
      if (!v.online && const {'offered', 'restart_required', 'waiting_conditions'}.contains(s))
        const Text('The vehicle is offline. Choose an option once it is back online.', style: TextStyle(color: warn))
      else if (const {'offered', 'waiting_conditions'}.contains(s)) ...[
        FilledButton(
            onPressed: _busy ? null : () => _decide('install_when_parked', 'Sent. It installs when parked'),
            child: const Text('Install when parked')),
        if (s == 'offered')
          const Padding(padding: EdgeInsets.only(top: 6), child: Text(_needs, style: TextStyle(color: muted))),
        // A required update cannot be postponed: the vehicle would then never install it by itself.
        if (!o.mandatory) ...[
          const SizedBox(height: 8),
          OutlinedButton(
              onPressed: _busy ? null : () => _decide('later', 'Sent. Reminder in 1 hour', minutes: 60),
              child: const Text('Remind me in 1 hour')),
          TextButton(
              onPressed: _busy ? null : () => _decide('skip', 'Sent. This version will be skipped'),
              child: const Text('Skip this version')),
        ],
      ] else if (s == 'restart_required') ...[
        FilledButton(onPressed: _busy ? null : _confirmRestart, child: const Text('Restart now')),
        const SizedBox(height: 8),
        OutlinedButton(
            onPressed: _busy ? null : () => _decide('restart_later', 'Sent. You can restart whenever you like'),
            child: const Text('Restart later')),
      ],
      if (_note != null)
        Padding(padding: const EdgeInsets.only(top: 12), child: Text(_note!, style: TextStyle(color: _failed ? bad : good))),
      const SizedBox(height: 24),
      const Text('Installed', style: TextStyle(fontWeight: FontWeight.w600)),
      const SizedBox(height: 4),
      Text('Vehicle system ${v.swVersion == '?' ? 'version not reported' : v.swVersion}', style: const TextStyle(color: muted)),
      for (final a in o.apps.entries) Text('${a.key} ${a.value}', style: const TextStyle(color: muted)),
    ]);
  }
}
