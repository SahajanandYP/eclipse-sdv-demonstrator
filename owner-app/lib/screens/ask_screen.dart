import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../driver_service.dart';
import '../models.dart';
import '../theme.dart';

/// Ask questions about the vehicle. Answers come from an AI that can only read, never control.
class AskScreen extends StatefulWidget {
  final Vehicle v;
  const AskScreen({super.key, required this.v});
  @override
  State<AskScreen> createState() => _AskScreenState();
}

class _AskScreenState extends State<AskScreen> {
  final _text = TextEditingController();
  final _scroll = ScrollController();

  Future<void> _send() async {
    final q = _text.text.trim();
    final s = context.read<DriverService>();
    if (q.isEmpty || s.chatFor(widget.v.vid).any((t) => t.pending)) return;
    _text.clear();
    final done = s.ask(q);
    await Future<void>.delayed(const Duration(milliseconds: 100));
    _toEnd();
    await done;
    _toEnd();
  }

  void _toEnd() {
    if (_scroll.hasClients) _scroll.animateTo(_scroll.position.maxScrollExtent, duration: const Duration(milliseconds: 200), curve: Curves.easeOut);
  }

  @override
  Widget build(BuildContext context) {
    final s = context.watch<DriverService>();
    final chat = s.chatFor(widget.v.vid);
    final busy = chat.any((t) => t.pending);
    return Column(children: [
      Expanded(
        child: chat.isEmpty
            ? const Center(
                child: Padding(
                  padding: EdgeInsets.all(32),
                  child: Text(
                      'Ask about your vehicle, for example “Why is there a warning?” or “Is it safe to drive?”\n\n'
                      'Answers are AI-generated and can be wrong. The assistant only reads information; it cannot control the vehicle.',
                      textAlign: TextAlign.center,
                      style: TextStyle(color: muted)),
                ),
              )
            : ListView(controller: _scroll, padding: const EdgeInsets.all(16), children: [
                for (final t in chat) ...[
                  Align(
                    alignment: Alignment.centerRight,
                    child: Container(
                      constraints: const BoxConstraints(maxWidth: 320),
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(color: accent.withValues(alpha: 0.18), borderRadius: BorderRadius.circular(12)),
                      child: Text(t.question),
                    ),
                  ),
                  const SizedBox(height: 8),
                  Align(
                    alignment: Alignment.centerLeft,
                    child: Container(
                      constraints: const BoxConstraints(maxWidth: 340),
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(color: surface, borderRadius: BorderRadius.circular(12)),
                      child: t.pending
                          ? const Row(mainAxisSize: MainAxisSize.min, children: [
                              SizedBox(width: 14, height: 14, child: CircularProgressIndicator(strokeWidth: 2)),
                              SizedBox(width: 8),
                              Text('Thinking…', style: TextStyle(color: muted)),
                            ])
                          : Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                              if (t.error != null)
                                Text(t.error!, style: const TextStyle(color: bad))
                              else ...[
                                SelectableText(t.answer!),
                                const SizedBox(height: 6),
                                const Text('AI-generated, can be wrong', style: TextStyle(color: muted, fontSize: 11)),
                              ],
                            ]),
                    ),
                  ),
                  const SizedBox(height: 16),
                ],
              ]),
      ),
      SafeArea(
        top: false,
        child: Padding(
          padding: const EdgeInsets.fromLTRB(12, 4, 12, 8),
          child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
            Expanded(
              child: TextField(
                controller: _text,
                maxLength: 500,
                minLines: 1,
                maxLines: 4,
                textInputAction: TextInputAction.send,
                onSubmitted: (_) => _send(),
                decoration: const InputDecoration(hintText: 'Ask about your vehicle', border: OutlineInputBorder(), counterText: ''),
              ),
            ),
            const SizedBox(width: 8),
            IconButton.filled(onPressed: busy ? null : _send, icon: const Icon(Icons.send)),
          ]),
        ),
      ),
    ]);
  }
}
