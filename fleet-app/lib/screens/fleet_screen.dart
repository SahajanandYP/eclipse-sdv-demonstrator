import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../hub_service.dart';
import '../main.dart';
import '../models.dart';
import 'vehicle_screen.dart';

class FleetScreen extends StatelessWidget {
  const FleetScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final hub = context.watch<HubService>();
    final list = hub.vehicles.values.toList()..sort((a, b) => a.vid.compareTo(b.vid));
    return Scaffold(
      appBar: AppBar(
        title: const Text('Fleet'),
        actions: [
          LinkChip(state: hub.link, rtt: hub.lastRttMs),
          PopupMenuButton<String>(
            onSelected: (v) => v == 'out' ? hub.signOut() : null,
            itemBuilder: (_) => [
              PopupMenuItem(enabled: false, child: Text('${hub.email} · ${hub.role}')),
              const PopupMenuItem(value: 'out', child: Text('Sign out')),
            ],
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: () => hub.refreshFleet().catchError((_) {}),
        child: list.isEmpty
            ? ListView(children: const [
                SizedBox(height: 120),
                Center(child: Text('No vehicles yet', style: TextStyle(fontSize: 18))),
                SizedBox(height: 8),
                Center(
                    child: Text('A vehicle appears here once it connects to the hub.',
                        style: TextStyle(color: muted))),
              ])
            : ListView.separated(
                padding: const EdgeInsets.all(16),
                itemCount: list.length,
                separatorBuilder: (_, __) => const SizedBox(height: 12),
                itemBuilder: (_, i) => _VehicleTile(v: list[i]),
              ),
      ),
    );
  }
}

class _VehicleTile extends StatelessWidget {
  final Vehicle v;
  const _VehicleTile({required this.v});

  @override
  Widget build(BuildContext context) {
    final updatePending = !{'idle', 'success', 'failed', 'rolled_back'}.contains(v.ota.state);
    return Card(
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => VehicleScreen(vid: v.vid))),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              PresenceDot(online: v.online),
              const SizedBox(width: 10),
              Expanded(child: Text(v.vid, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w600))),
              Text('v${v.swVersion}', style: const TextStyle(color: muted)),
            ]),
            const SizedBox(height: 12),
            Wrap(spacing: 8, runSpacing: 8, children: [
              Pill('${v.speed.toStringAsFixed(1)} km/h'),
              Pill('${v.soc.toStringAsFixed(0)} %', color: v.soc < 15 ? bad : null),
              Pill('Gear ${v.gear}'),
              Pill('CAN: ${v.canSource}'),
              if (v.faults.isNotEmpty) Pill('${v.faults.length} fault${v.faults.length > 1 ? 's' : ''}', color: bad),
              if (updatePending) const Pill('Update', color: warn),
            ]),
          ]),
        ),
      ),
    );
  }
}

class PresenceDot extends StatelessWidget {
  final bool online;
  const PresenceDot({super.key, required this.online});
  @override
  Widget build(BuildContext context) => Container(
        width: 10,
        height: 10,
        decoration: BoxDecoration(shape: BoxShape.circle, color: online ? good : muted),
      );
}

class Pill extends StatelessWidget {
  final String text;
  final Color? color;
  const Pill(this.text, {super.key, this.color});
  @override
  Widget build(BuildContext context) {
    final c = color ?? muted;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: c.withValues(alpha: 0.6)),
      ),
      child: Text(text, style: TextStyle(color: color ?? Colors.white70, fontSize: 13)),
    );
  }
}

class LinkChip extends StatelessWidget {
  final LinkState state;
  final int? rtt;
  const LinkChip({super.key, required this.state, this.rtt});
  @override
  Widget build(BuildContext context) {
    final (label, color) = switch (state) {
      LinkState.connected => (rtt != null ? 'Live · $rtt ms' : 'Live', good),
      LinkState.connecting => ('Connecting', warn),
      LinkState.reconnecting => ('Reconnecting', warn),
      LinkState.signedOut => ('Signed out', muted),
    };
    return Center(child: Padding(padding: const EdgeInsets.only(right: 4), child: Pill(label, color: color)));
  }
}
