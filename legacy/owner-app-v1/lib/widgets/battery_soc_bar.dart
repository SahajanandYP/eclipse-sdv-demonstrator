import 'package:flutter/material.dart';

class BatterySocBar extends StatelessWidget {
  final double soc;

  const BatterySocBar({Key? key, required this.soc}) : super(key: key);

  Color _getSocColor(double value) {
    if (value > 50.0) return const Color(0xFF00FF88); // Neon Green
    if (value > 20.0) return const Color(0xFFFFB800); // Neon Amber
    return const Color(0xFFFF2A55); // Neon Red
  }

  @override
  Widget build(BuildContext context) {
    final color = _getSocColor(soc);
    final clampedSoc = soc.clamp(0.0, 100.0);

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      decoration: BoxDecoration(
        color: const Color(0xFF131A26),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: const Color(0xFF1F2B3E), width: 1.5),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Row(
                children: [
                  Icon(
                    clampedSoc > 20 ? Icons.battery_charging_full : Icons.battery_alert,
                    color: color,
                    size: 20,
                  ),
                  const SizedBox(width: 8),
                  const Text(
                    'TRACTION BATTERY',
                    style: TextStyle(
                      color: Colors.white70,
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                      letterSpacing: 1.2,
                    ),
                  ),
                ],
              ),
              Text(
                '${clampedSoc.toStringAsFixed(1)}%',
                style: TextStyle(
                  color: color,
                  fontSize: 18,
                  fontWeight: FontWeight.w800,
                  fontFamily: 'monospace',
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          ClipRRect(
            borderRadius: BorderRadius.circular(6),
            child: Container(
              height: 12,
              color: const Color(0xFF0B1017),
              child: FractionallySizedBox(
                alignment: Alignment.centerLeft,
                widthFactor: clampedSoc / 100.0,
                child: Container(
                  decoration: BoxDecoration(
                    color: color,
                    boxShadow: [
                      BoxShadow(
                        color: color.withOpacity(0.6),
                        blurRadius: 8,
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
          const SizedBox(height: 6),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: const [
              Text('0%', style: TextStyle(color: Colors.white30, fontSize: 10)),
              Text('50%', style: TextStyle(color: Colors.white30, fontSize: 10)),
              Text('100%', style: TextStyle(color: Colors.white30, fontSize: 10)),
            ],
          ),
        ],
      ),
    );
  }
}
