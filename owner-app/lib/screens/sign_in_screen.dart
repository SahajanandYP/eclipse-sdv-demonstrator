import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../driver_service.dart';
import '../theme.dart';
import 'code_screen.dart';

class SignInScreen extends StatefulWidget {
  const SignInScreen({super.key});
  @override
  State<SignInScreen> createState() => _SignInScreenState();
}

class _SignInScreenState extends State<SignInScreen> {
  final _url = TextEditingController();
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _busy = false, _advanced = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    final s = context.read<DriverService>();
    _url.text = s.hubUrl;
    _email.text = s.email;
  }

  Future<void> _submit() async {
    if (_email.text.trim().isEmpty || _password.text.isEmpty) {
      setState(() => _error = 'Enter your email and password.');
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await context.read<DriverService>().signIn(_url.text, _email.text, _password.text);
    } on HubException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _openCode({required bool forgot}) => Navigator.of(context).push(MaterialPageRoute(
      builder: (_) => CodeScreen(hubUrl: _url.text, email: _email.text, askForCode: forgot)));

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                const Icon(Icons.electric_car_rounded, size: 56, color: accent),
                const SizedBox(height: 12),
                const Text('My Vehicle', textAlign: TextAlign.center, style: TextStyle(fontSize: 28, fontWeight: FontWeight.w700)),
                const SizedBox(height: 4),
                const Text('Sign in to see your vehicle', textAlign: TextAlign.center, style: TextStyle(color: muted)),
                const SizedBox(height: 32),
                TextField(
                  controller: _email,
                  keyboardType: TextInputType.emailAddress,
                  autocorrect: false,
                  decoration: const InputDecoration(labelText: 'Email', border: OutlineInputBorder()),
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: _password,
                  obscureText: true,
                  onSubmitted: (_) => _submit(),
                  decoration: const InputDecoration(labelText: 'Password', border: OutlineInputBorder()),
                ),
                if (_advanced) ...[
                  const SizedBox(height: 12),
                  TextField(
                    controller: _url,
                    keyboardType: TextInputType.url,
                    autocorrect: false,
                    decoration: const InputDecoration(labelText: 'Service address', border: OutlineInputBorder()),
                  ),
                ],
                if (_error != null) ...[
                  const SizedBox(height: 12),
                  Text(_error!, style: const TextStyle(color: bad)),
                ],
                const SizedBox(height: 20),
                FilledButton(
                  onPressed: _busy ? null : _submit,
                  style: FilledButton.styleFrom(padding: const EdgeInsets.symmetric(vertical: 14)),
                  child: _busy
                      ? const SizedBox(height: 18, width: 18, child: CircularProgressIndicator(strokeWidth: 2))
                      : const Text('Sign in'),
                ),
                TextButton(
                  onPressed: _busy ? null : () => _openCode(forgot: false),
                  child: const Text('I have a code'),
                ),
                TextButton(
                  onPressed: _busy ? null : () => _openCode(forgot: true),
                  child: const Text('Forgot password', style: TextStyle(color: muted)),
                ),
                TextButton(
                  onPressed: () => setState(() => _advanced = !_advanced),
                  child: Text(_advanced ? 'Hide service address' : 'Service address', style: const TextStyle(color: muted)),
                ),
              ]),
            ),
          ),
        ),
      ),
    );
  }
}
