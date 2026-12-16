import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../driver_service.dart';
import '../theme.dart';

class AccountScreen extends StatefulWidget {
  const AccountScreen({super.key});
  @override
  State<AccountScreen> createState() => _AccountScreenState();
}

class _AccountScreenState extends State<AccountScreen> {
  final _current = TextEditingController();
  final _next = TextEditingController();
  String? _note;
  bool _failed = false;

  Future<void> _change() async {
    try {
      await context.read<DriverService>().changePassword(_current.text, _next.text);
      _note = 'Password changed';
      _failed = false;
      _current.clear();
      _next.clear();
    } on HubException catch (e) {
      _note = e.message;
      _failed = true;
    }
    if (mounted) setState(() {});
  }

  @override
  Widget build(BuildContext context) {
    final s = context.watch<DriverService>();
    return Scaffold(
      appBar: AppBar(title: const Text('Account')),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        Card(child: ListTile(leading: const Icon(Icons.person_outline), title: Text(s.email), subtitle: const Text('Signed in'))),
        const SizedBox(height: 16),
        const Text('My vehicles', style: TextStyle(fontWeight: FontWeight.w600)),
        for (final id in s.myVehicles)
          ListTile(contentPadding: EdgeInsets.zero, leading: const Icon(Icons.electric_car_outlined), title: Text(id)),
        const SizedBox(height: 16),
        const Text('Change password', style: TextStyle(fontWeight: FontWeight.w600)),
        const SizedBox(height: 8),
        TextField(controller: _current, obscureText: true, decoration: const InputDecoration(labelText: 'Current password', border: OutlineInputBorder())),
        const SizedBox(height: 8),
        TextField(controller: _next, obscureText: true, decoration: const InputDecoration(labelText: 'New password (8 to 72 characters)', border: OutlineInputBorder())),
        const SizedBox(height: 8),
        OutlinedButton(onPressed: _change, child: const Text('Change password')),
        if (_note != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(_note!, style: TextStyle(color: _failed ? bad : good))),
        const SizedBox(height: 32),
        FilledButton.tonalIcon(
          onPressed: () async {
            final nav = Navigator.of(context);
            await s.signOut();
            nav.popUntil((r) => r.isFirst);
          },
          icon: const Icon(Icons.logout),
          label: const Text('Sign out'),
        ),
      ]),
    );
  }
}
