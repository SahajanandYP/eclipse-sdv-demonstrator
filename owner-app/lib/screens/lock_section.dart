import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../driver_service.dart';
import '../models.dart';
import '../theme.dart';

/// Auto/Manual badge, brake state and the companion lock.
/// Lock = the vehicle applies its brake and stops its auto sequence. Unlock = it releases the brake; it never drives by itself.
/// Shown only when the hub sends the interface; the lock buttons only in the vehicle's Auto mode.
class LockSection extends StatelessWidget {
  final Vehicle v;
  const LockSection({super.key, required this.v});

  Future<void> _ask(BuildContext context, bool lock) async {
    final s = context.read<DriverService>();
    final yes = await showDialog<bool>(
      context: context,
      builder: (c) => AlertDialog(
        title: Text(lock ? 'Apply the brake?' : 'Release the brake?'),
        content: Text(lock
            ? 'The vehicle applies its brake and stops its automatic sequence.'
            : 'The vehicle will not move by itself.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(c, true), child: Text(lock ? 'Apply brake' : 'Release brake')),
        ],
      ),
    );
    if (yes == true) await s.setLock(lock);
  }

  @override
  Widget build(BuildContext context) {
    final s = context.watch<DriverService>();
    final d = v.dbw;
    if (!v.hasLockFields || d == null) return const SizedBox.shrink();
    final showLock = d.auto && !s.lockFeatureOff.contains(v.vid);
    final pending = s.lockPending != null && s.lockPendingVid == v.vid;
    final l = v.lock;
    final canTap = v.online && v.lockAvailable && !pending;
    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                decoration: BoxDecoration(
                    color: (d.auto ? accent : muted).withValues(alpha: 0.18), borderRadius: BorderRadius.circular(20)),
                child: Text(d.auto ? 'AUTO' : 'MANUAL',
                    style: TextStyle(fontWeight: FontWeight.w700, color: d.auto ? accent : muted, letterSpacing: 1)),
              ),
              const Spacer(),
              Icon(Icons.do_not_step, size: 18, color: d.brakeApplied ? warn : muted),
              const SizedBox(width: 6),
              Text('Brake: ${d.brakeApplied ? 'Applied' : 'Released'}'),
            ]),
            if (showLock) ...[
              const SizedBox(height: 14),
              Text(l == null || l.locked == null ? 'Lock state not confirmed yet' : (l.locked! ? 'Locked' : 'Unlocked'),
                  style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w600)),
              if (l != null && !l.ok && l.reason != null)
                Padding(padding: const EdgeInsets.only(top: 4), child: Text(l.reason!, style: const TextStyle(color: warn))),
              const SizedBox(height: 12),
              Row(children: [
                Expanded(
                  child: FilledButton.icon(
                    onPressed: canTap ? () => _ask(context, true) : null,
                    icon: const Icon(Icons.lock_outline),
                    label: const Text('Lock'),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: canTap ? () => _ask(context, false) : null,
                    icon: const Icon(Icons.lock_open),
                    label: const Text('Unlock'),
                  ),
                ),
              ]),
              const SizedBox(height: 8),
              if (pending)
                const Row(children: [
                  SizedBox(width: 14, height: 14, child: CircularProgressIndicator(strokeWidth: 2)),
                  SizedBox(width: 8),
                  Text('Waiting for vehicle...', style: TextStyle(color: muted)),
                ])
              else if (s.lockNote != null && s.lockNoteIsError)
                Text(s.lockNote!, style: const TextStyle(color: bad))
              else if (!v.lockAvailable)
                const Text('Not available right now', style: TextStyle(color: muted)),
              const SizedBox(height: 4),
              const Text('Lock applies the brake. Unlock releases it; the vehicle never drives by itself.',
                  style: TextStyle(color: muted, fontSize: 12)),
            ],
          ]),
        ),
      ),
    );
  }
}
