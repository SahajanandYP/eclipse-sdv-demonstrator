import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../hub_service.dart';
import '../main.dart';
import '../models.dart';
import '../widgets/battery_soc_bar.dart';
import '../widgets/gear_indicator.dart';
import '../widgets/speed_history_chart.dart';
import '../widgets/speedometer_gauge.dart';
import '../widgets/steering_wheel_dial.dart';
import 'fleet_screen.dart';

class VehicleScreen extends StatefulWidget {
  final String vid;
  const VehicleScreen({super.key, required this.vid});
  @override
  State<VehicleScreen> createState() => _VehicleScreenState();
}

class _VehicleScreenState extends State<VehicleScreen> {
  late final HubService _hub;

  @override
  void initState() {
    super.initState();
    _hub = context.read<HubService>();
    WidgetsBinding.instance.addPostFrameCallback((_) => _hub.watch(widget.vid));
  }

  @override
  void dispose() {
    _hub.watch(null);
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final hub = context.watch<HubService>();
    final v = hub.vehicles[widget.vid] ?? Vehicle.empty(widget.vid);
    final tabs = [
      const Tab(text: 'Live'),
      const Tab(text: 'Diagnostics'),
      const Tab(text: 'Updates'),
      if (hub.isEngineer) const Tab(text: 'Simulator'),
    ];
    return DefaultTabController(
      length: tabs.length,
      child: Scaffold(
        appBar: AppBar(
          title: Row(children: [PresenceDot(online: v.online), const SizedBox(width: 10), Text(v.vid)]),
          actions: [LinkChip(state: hub.link, rtt: hub.lastRttMs), const SizedBox(width: 8)],
          bottom: TabBar(tabs: tabs, isScrollable: true),
        ),
        body: TabBarView(children: [
          _LiveTab(v: v, history: hub.speedHistory),
          _DiagTab(vid: v.vid),
          _UpdatesTab(v: v),
          if (hub.isEngineer) _SimTab(vid: v.vid),
        ]),
      ),
    );
  }
}

// ---------------- Live ----------------
class _LiveTab extends StatelessWidget {
  final Vehicle v;
  final List<double> history;
  const _LiveTab({required this.v, required this.history});

  @override
  Widget build(BuildContext context) {
    final age = v.dataAge;
    final ageText = age == null ? 'no data yet' : (age.inSeconds < 2 ? 'live' : '${age.inSeconds} s old');
    return ListView(padding: const EdgeInsets.all(16), children: [
      Wrap(spacing: 8, runSpacing: 8, children: [
        Pill(v.online ? 'Online' : 'Offline', color: v.online ? good : muted),
        Pill('Data $ageText', color: v.stale ? warn : good),
        Pill('CAN: ${v.canSource}'),
        if (v.latencyMs != null) Pill('CAN→hub ${v.latencyMs} ms'),
        Pill('OS ${v.swVersion}'),
      ]),
      const SizedBox(height: 16),
      Opacity(
        opacity: v.stale ? 0.45 : 1,
        child: Column(children: [
          SizedBox(height: 240, child: SpeedometerGauge(speed: v.speed, maxSpeed: 20)),
          const SizedBox(height: 12),
          GearIndicator(activeGear: v.gear),
          const SizedBox(height: 16),
          Row(children: [
            Expanded(child: Card(child: Padding(padding: const EdgeInsets.all(12), child: BatterySocBar(soc: v.soc)))),
            const SizedBox(width: 12),
            SizedBox(width: 140, height: 140, child: SteeringWheelDial(angle: v.steer)),
          ]),
          const SizedBox(height: 12),
          Row(children: [
            Expanded(child: _Bar(label: 'Throttle', value: v.throttle)),
            const SizedBox(width: 12),
            Expanded(child: _Bar(label: 'Brake', value: v.brake)),
          ]),
          const SizedBox(height: 12),
          SizedBox(height: 160, child: SpeedHistoryChart(history: List.of(history), maxSpeed: 20)),
        ]),
      ),
    ]);
  }
}

class _Bar extends StatelessWidget {
  final String label;
  final double value;
  const _Bar({required this.label, required this.value});
  @override
  Widget build(BuildContext context) => Card(
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('$label  ${value.toStringAsFixed(0)} %', style: const TextStyle(color: muted)),
            const SizedBox(height: 8),
            LinearProgressIndicator(value: (value / 100).clamp(0.0, 1.0), minHeight: 6),
          ]),
        ),
      );
}

// ---------------- Diagnostics ----------------
class _DiagTab extends StatefulWidget {
  final String vid;
  const _DiagTab({required this.vid});
  @override
  State<_DiagTab> createState() => _DiagTabState();
}

class _DiagTabState extends State<_DiagTab> {
  static const _resources = {
    'faults': 'Faults',
    'components': 'Components',
    'can': 'CAN bus',
    'system': 'System',
    'ota': 'Update status',
    'sovd': 'OpenSOVD',
    'logs': 'Logs',
  };
  String _selected = 'faults';
  String _logName = 'sdv-uplink';
  final _sovdPath = TextEditingController(text: 'sovd/v1/components');
  Map<String, dynamic>? _data;
  List<FleetEvent> _history = [];
  String? _error;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final hub = context.read<HubService>();
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final data = await hub.diagnostics(widget.vid, _selected,
          name: _selected == 'logs' ? _logName : null, path: _selected == 'sovd' ? _sovdPath.text : null);
      final hist = _selected == 'faults' ? await hub.loadEvents(widget.vid) : _history;
      setState(() {
        _data = data;
        _history = hist;
      });
    } on HubException catch (e) {
      setState(() => _error = e.message);
    } catch (e) {
      setState(() => _error = 'The vehicle did not answer: $e');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final hub = context.watch<HubService>();
    final live = hub.vehicles[widget.vid]?.faults ?? [];
    return ListView(padding: const EdgeInsets.all(16), children: [
      Wrap(spacing: 8, runSpacing: 8, children: [
        for (final e in _resources.entries)
          if (e.key != 'logs' || hub.isEngineer)
            ChoiceChip(
              label: Text(e.value),
              selected: _selected == e.key,
              onSelected: (_) {
                setState(() => _selected = e.key);
                _load();
              },
            ),
      ]),
      if (_selected == 'logs') ...[
        const SizedBox(height: 12),
        DropdownButtonFormField<String>(
          initialValue: _logName,
          decoration: const InputDecoration(labelText: 'Service or app', border: OutlineInputBorder()),
          items: const ['sdv-uplink', 'sdv-ota-agent', 'sdv-diag-agent', 'sdv-health-check',
                  'vehicle-gateway', 'can-feeder', 'can-sim']
              .map((n) => DropdownMenuItem(value: n, child: Text(n)))
              .toList(),
          onChanged: (n) {
            if (n != null) {
              setState(() => _logName = n);
              _load();
            }
          },
        ),
      ],
      if (_selected == 'sovd') ...[
        const SizedBox(height: 12),
        TextField(
          controller: _sovdPath,
          decoration: const InputDecoration(
              labelText: 'SOVD resource (ISO 17978)', border: OutlineInputBorder(), prefixText: '/'),
          onSubmitted: (_) => _load(),
        ),
      ],
      const SizedBox(height: 16),
      if (_selected == 'faults') ...[
        Text('Active now (${live.length})', style: const TextStyle(fontWeight: FontWeight.w600)),
        const SizedBox(height: 8),
        if (live.isEmpty) const Text('No active faults', style: TextStyle(color: good)),
        for (final f in live)
          Card(
            child: ListTile(
              leading: Icon(Icons.warning_amber_rounded, color: f['severity'] == 'critical' ? bad : warn),
              title: Text(f['text']?.toString() ?? f['code'].toString()),
              subtitle: Text('${f['code']} · ${f['severity']}'),
            ),
          ),
        const SizedBox(height: 16),
        const Text('Recent events', style: TextStyle(fontWeight: FontWeight.w600)),
        const SizedBox(height: 8),
        for (final e in _history.take(20))
          ListTile(
            dense: true,
            contentPadding: EdgeInsets.zero,
            title: Text('${e.code} ${e.state}'),
            subtitle: Text('${e.text}\n${e.time.toLocal()}'.trim()),
          ),
      ],
      if (_busy) const Padding(padding: EdgeInsets.all(24), child: Center(child: CircularProgressIndicator())),
      if (_error != null) Text(_error!, style: const TextStyle(color: bad)),
      if (!_busy && _error == null && _data != null && _selected != 'faults')
        Card(
          child: Padding(
            padding: const EdgeInsets.all(12),
            child: SelectableText(
              _selected == 'logs'
                  ? ((_data!['lines'] as List?) ?? []).join('\n')
                  : const JsonEncoder.withIndent('  ').convert(_data),
              style: const TextStyle(fontFamily: 'monospace', fontSize: 12),
            ),
          ),
        ),
      const SizedBox(height: 12),
      OutlinedButton.icon(onPressed: _busy ? null : _load, icon: const Icon(Icons.refresh), label: const Text('Refresh')),
    ]);
  }
}

// ---------------- Updates (OTA with consent) ----------------
class _UpdatesTab extends StatefulWidget {
  final Vehicle v;
  const _UpdatesTab({required this.v});
  @override
  State<_UpdatesTab> createState() => _UpdatesTabState();
}

class _UpdatesTabState extends State<_UpdatesTab> {
  String? _sent;
  String? _error;

  Future<void> _send(String action, {int? minutes}) async {
    setState(() {
      _error = null;
      _sent = null;
    });
    try {
      await context.read<HubService>().otaDecision(widget.v.vid, action, minutes: minutes);
      setState(() => _sent = 'Sent to the vehicle');
    } on HubException catch (e) {
      setState(() => _error = e.message);
    }
  }

  String _size(int b) => b > 1 << 20 ? '${(b / (1 << 20)).toStringAsFixed(0)} MB' : '${(b / 1024).ceil()} KB';

  @override
  Widget build(BuildContext context) {
    final o = widget.v.ota;
    final s = o.state;
    final title = switch (s) {
      'idle' => 'Up to date',
      'downloading' => 'Downloading update',
      'offered' => 'Update ready to install',
      'waiting_conditions' => 'Waiting to install',
      'installing' => 'Installing',
      'restart_required' => 'Restart to finish the update',
      'verifying' => 'Restarting and checking',
      'success' => 'Update installed',
      'failed' => 'Update failed',
      'rolled_back' => 'Update rolled back',
      _ => s,
    };
    return ListView(padding: const EdgeInsets.all(16), children: [
      Card(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Text('Installed', style: TextStyle(color: muted)),
            const SizedBox(height: 6),
            Text('Operating system ${o.osVersion}', style: const TextStyle(fontSize: 16)),
            for (final a in o.apps.entries) Text('${a.key} ${a.value}', style: const TextStyle(color: Colors.white70)),
          ]),
        ),
      ),
      const SizedBox(height: 16),
      Text(title, style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w600)),
      if (o.message.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 4), child: Text(o.message)),
      if (o.blockedReason != null && s == 'waiting_conditions')
        Padding(padding: const EdgeInsets.only(top: 6), child: Text(o.blockedReason!, style: const TextStyle(color: warn))),
      if (o.snoozedUntil != null && s == 'offered')
        Text('Reminder at ${TimeOfDay.fromDateTime(o.snoozedUntil!).format(context)}',
            style: const TextStyle(color: muted)),
      if (o.offerName != null && s != 'idle') ...[
        const SizedBox(height: 12),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(o.offerName!, style: const TextStyle(fontWeight: FontWeight.w600)),
              for (final m in o.modules)
                Text('${m.type == 'os' ? 'Operating system' : 'App'} ${m.name} ${m.version}'
                    '${m.size > 0 ? ' · ${_size(m.size)}' : ''}'),
              if (o.needsRestart) const Text('Needs a restart, which you choose', style: TextStyle(color: muted)),
              if (o.mandatory) const Text('Mandatory update', style: TextStyle(color: warn)),
            ]),
          ),
        ),
      ],
      if (s == 'downloading') ...[
        const SizedBox(height: 12),
        LinearProgressIndicator(value: o.progress > 0 ? o.progress : null),
      ],
      if (s == 'installing' || s == 'verifying')
        const Padding(padding: EdgeInsets.all(16), child: LinearProgressIndicator()),
      const SizedBox(height: 16),
      if (s == 'offered') ...[
        FilledButton(onPressed: () => _send('install_now'), child: const Text('Install now')),
        const SizedBox(height: 8),
        OutlinedButton(onPressed: () => _send('install_when_parked'), child: const Text('Install when parked')),
        const SizedBox(height: 8),
        OutlinedButton(onPressed: () => _send('later', minutes: 60), child: const Text('Remind me in 1 hour')),
        if (!o.mandatory) ...[
          const SizedBox(height: 8),
          TextButton(onPressed: () => _send('skip'), child: const Text('Skip this version')),
        ],
      ],
      if (s == 'waiting_conditions')
        OutlinedButton(onPressed: () => _send('later', minutes: 60), child: const Text('Not now, remind me later')),
      if (s == 'restart_required') ...[
        FilledButton(onPressed: () => _send('restart_now'), child: const Text('Restart now')),
        const SizedBox(height: 8),
        OutlinedButton(onPressed: () => _send('restart_later'), child: const Text('Restart later')),
      ],
      if (_sent != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(_sent!, style: const TextStyle(color: good))),
      if (_error != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(_error!, style: const TextStyle(color: bad))),
    ]);
  }
}

// ---------------- Simulator (engineer) ----------------
class _SimTab extends StatefulWidget {
  final String vid;
  const _SimTab({required this.vid});
  @override
  State<_SimTab> createState() => _SimTabState();
}

class _SimTabState extends State<_SimTab> {
  static const _scenarios = {
    'drive': ('Drive cycle', 'Park, drive to 6 km/h, steer, brake, park — repeats every 60 s'),
    'idle': ('Idle', 'Parked, nothing moving'),
    'hard_brake': ('Hard brake', 'Emergency-style stop, then Park'),
    'low_battery': ('Low battery', 'Battery drops below 15 %: raises a fault'),
    'can_silent': ('CAN silent', 'Stops all CAN frames: raises a fault, data goes stale'),
  };
  String? _status;

  Future<void> _set(String s) async {
    try {
      await context.read<HubService>().simScenario(widget.vid, s);
      setState(() => _status = 'Scenario "${_scenarios[s]!.$1}" sent');
    } on HubException catch (e) {
      setState(() => _status = e.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListView(padding: const EdgeInsets.all(16), children: [
      const Text('Vehicle simulator', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w600)),
      const Text('Used when no real CAN bus is connected. A plugged-in PCAN always takes priority.',
          style: TextStyle(color: muted)),
      const SizedBox(height: 12),
      for (final e in _scenarios.entries)
        Card(
          child: ListTile(
            title: Text(e.value.$1),
            subtitle: Text(e.value.$2),
            trailing: const Icon(Icons.play_arrow),
            onTap: () => _set(e.key),
          ),
        ),
      if (_status != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(_status!)),
    ]);
  }
}
