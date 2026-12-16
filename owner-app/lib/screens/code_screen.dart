import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../driver_service.dart';
import '../theme.dart';

/// Sign in with the one-time code from the invitation email and choose your own password.
/// With [askForCode] a button first asks the service to email a new code.
class CodeScreen extends StatefulWidget {
  final String hubUrl, email;
  final bool askForCode;
  const CodeScreen({super.key, required this.hubUrl, required this.email, this.askForCode = false});
  @override
  State<CodeScreen> createState() => _CodeScreenState();
}

class _CodeScreenState extends State<CodeScreen> {
  late final _email = TextEditingController(text: widget.email);
  final _code = TextEditingController();
  final _pw1 = TextEditingController();
  final _pw2 = TextEditingController();
  bool _busy = false;
  String? _error, _info;

  Future<void> _send() async {
    if (_email.text.trim().isEmpty) {
      setState(() => _error = 'Enter your email first.');
      return;
    }
    setState(() {
      _busy = true;
      _error = _info = null;
    });
    try {
      _info = await context.read<DriverService>().forgotPassword(widget.hubUrl, _email.text);
    } on HubException catch (e) {
      _error = e.message;
    }
    if (mounted) setState(() => _busy = false);
  }

  Future<void> _submit() async {
    final String? problem = _email.text.trim().isEmpty
        ? 'Enter your email.'
        : _code.text.trim().isEmpty
            ? 'Enter the code from the email.'
            : (_pw1.text.length < 8 || _pw1.text.length > 72)
                ? 'Use a password of 8 to 72 characters.'
                : _pw1.text != _pw2.text
                    ? 'The two passwords are not the same.'
                    : null;
    if (problem != null) {
      setState(() => _error = problem);
      return;
    }
    setState(() {
      _busy = true;
      _error = _info = null;
    });
    final nav = Navigator.of(context);
    try {
      await context.read<DriverService>().acceptInvite(widget.hubUrl, _email.text, _code.text, _pw1.text);
      nav.popUntil((r) => r.isFirst); // the app is now signed in behind this screen
      return;
    } on HubException catch (e) {
      _error = e.message;
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(widget.askForCode ? 'Forgot password' : 'I have a code')),
      body: SafeArea(
        child: ListView(padding: const EdgeInsets.all(24), children: [
          TextField(
              controller: _email,
              keyboardType: TextInputType.emailAddress,
              autocorrect: false,
              decoration: const InputDecoration(labelText: 'Email', border: OutlineInputBorder())),
          if (widget.askForCode) ...[
            const SizedBox(height: 12),
            OutlinedButton(onPressed: _busy ? null : _send, child: const Text('Email me a code')),
          ],
          const SizedBox(height: 20),
          const Text('Enter the code you were sent (like ABCD-EFGH) and choose a password.', style: TextStyle(color: muted)),
          const SizedBox(height: 12),
          TextField(
              controller: _code,
              autocorrect: false,
              textCapitalization: TextCapitalization.characters,
              decoration: const InputDecoration(labelText: 'Code', border: OutlineInputBorder())),
          const SizedBox(height: 12),
          TextField(
              controller: _pw1,
              obscureText: true,
              decoration: const InputDecoration(labelText: 'New password (8 to 72 characters)', border: OutlineInputBorder())),
          const SizedBox(height: 12),
          TextField(
              controller: _pw2,
              obscureText: true,
              onSubmitted: (_) => _submit(),
              decoration: const InputDecoration(labelText: 'New password again', border: OutlineInputBorder())),
          if (_info != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(_info!, style: const TextStyle(color: good))),
          if (_error != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(_error!, style: const TextStyle(color: bad))),
          const SizedBox(height: 20),
          FilledButton(
            onPressed: _busy ? null : _submit,
            style: FilledButton.styleFrom(padding: const EdgeInsets.symmetric(vertical: 14)),
            child: _busy
                ? const SizedBox(height: 18, width: 18, child: CircularProgressIndicator(strokeWidth: 2))
                : const Text('Set password and sign in'),
          ),
        ]),
      ),
    );
  }
}
