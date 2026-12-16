import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../attention.dart';
import '../driver_service.dart';
import '../theme.dart';
import 'account_screen.dart';
import 'ask_screen.dart';
import 'health_screen.dart';
import 'live_screen.dart';
import 'overview_screen.dart';
import 'updates_screen.dart';

class HomeShell extends StatefulWidget {
  const HomeShell({super.key});
  @override
  State<HomeShell> createState() => _HomeShellState();
}

class _HomeShellState extends State<HomeShell> {
  int _tab = 0;

  @override
  Widget build(BuildContext context) {
    final s = context.watch<DriverService>();
    final v = s.vehicle;
    final updateWaiting = v != null && const {'offered', 'restart_required'}.contains(v.ota.state);
    final faults = v == null ? 0 : attentionOf(v).length;
    final Widget? body = v == null
        ? const _NoVehicle()
        : [
            OverviewScreen(v: v, goTo: (i) => setState(() => _tab = i)),
            LiveScreen(v: v),
            HealthScreen(v: v),
            UpdatesScreen(v: v),
            AskScreen(v: v),
          ].elementAtOrNull(_tab);
    return Scaffold(
      appBar: AppBar(
        title: s.myVehicles.length > 1
            ? DropdownButtonHideUnderline(
                child: DropdownButton<String>(
                  value: s.selected,
                  style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w600),
                  items: [for (final id in s.myVehicles) DropdownMenuItem(value: id, child: Text(id))],
                  onChanged: (id) => id == null ? null : s.select(id),
                ),
              )
            : Text(s.selected ?? 'My Vehicle'),
        actions: [
          if (s.link != LinkState.connected)
            const Padding(
              padding: EdgeInsets.only(right: 4),
              child: Center(child: Text('Reconnecting…', style: TextStyle(color: warn, fontSize: 13))),
            ),
          IconButton(
            tooltip: 'Account',
            icon: const Icon(Icons.account_circle_outlined),
            onPressed: () => Navigator.of(context).push(MaterialPageRoute(builder: (_) => const AccountScreen())),
          ),
        ],
      ),
      body: body ?? const SizedBox(),
      bottomNavigationBar: v == null
          ? null
          : NavigationBar(
              selectedIndex: _tab,
              onDestinationSelected: (i) {
                setState(() => _tab = i);
                if (i == 2) {
                  s.loadEvents().catchError((_) {});
                  s.loadFaults();
                  s.loadHealth();
                }
              },
              destinations: [
                const NavigationDestination(icon: Icon(Icons.home_outlined), selectedIcon: Icon(Icons.home), label: 'Home'),
                const NavigationDestination(icon: Icon(Icons.speed), label: 'Live'),
                NavigationDestination(
                    icon: Badge(isLabelVisible: faults > 0, label: Text('$faults'), child: const Icon(Icons.health_and_safety_outlined)),
                    label: 'Health'),
                NavigationDestination(
                    icon: Badge(isLabelVisible: updateWaiting, child: const Icon(Icons.system_update_alt)), label: 'Updates'),
                const NavigationDestination(icon: Icon(Icons.chat_bubble_outline), selectedIcon: Icon(Icons.chat_bubble), label: 'Ask'),
              ],
            ),
    );
  }
}

class _NoVehicle extends StatelessWidget {
  const _NoVehicle();
  @override
  Widget build(BuildContext context) {
    final s = context.read<DriverService>();
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(32),
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          const Icon(Icons.no_crash_outlined, size: 56, color: muted),
          const SizedBox(height: 16),
          const Text('No vehicle on this account yet', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w600)),
          const SizedBox(height: 8),
          const Text('Ask your fleet operator to link your vehicle to your owner account.',
              textAlign: TextAlign.center, style: TextStyle(color: muted)),
          const SizedBox(height: 20),
          OutlinedButton.icon(
              onPressed: () => s.refresh().catchError((_) {}), icon: const Icon(Icons.refresh), label: const Text('Check again')),
        ]),
      ),
    );
  }
}
