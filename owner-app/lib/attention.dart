// What needs the owner's attention, in plain words.
import 'models.dart';
import 'theme.dart';

class Attention {
  final String title, help;
  final bool critical;
  const Attention(this.title, this.help, this.critical);
}

/// From the health report (items at level warn or bad); the fault table is only the fallback
/// for when the report has not arrived.
List<Attention> attentionOf(Vehicle v) {
  final h = v.health;
  if (h != null) {
    return [
      for (final i in h.items)
        if (i.needsAttention) Attention(i.title, i.action.isNotEmpty ? i.action : i.text, i.level == 'bad')
    ];
  }
  return [
    for (final f in v.faults)
      Attention(faultHelp[f['code']]?.$1 ?? f['text']?.toString() ?? 'Attention needed',
          faultHelp[f['code']]?.$2 ?? 'Contact your service team.', f['severity'] == 'critical')
  ];
}
