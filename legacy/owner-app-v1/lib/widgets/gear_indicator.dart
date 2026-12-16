import 'package:flutter/material.dart';

class GearIndicator extends StatelessWidget {
  final String activeGear; // 'P', 'R', 'N', 'D'

  const GearIndicator({Key? key, required this.activeGear}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    const gears = ['P', 'R', 'N', 'D'];
    final normalizedActive = activeGear.toUpperCase();

    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
      decoration: BoxDecoration(
        color: const Color(0xFF131A26),
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: const Color(0xFF1F2B3E), width: 1.5),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: gears.map((g) {
          final isSelected = (normalizedActive == g) ||
              (g == 'P' && normalizedActive.contains('PARK')) ||
              (g == 'R' && normalizedActive.contains('REV')) ||
              (g == 'N' && normalizedActive.contains('NEUT')) ||
              (g == 'D' && normalizedActive.contains('DRIVE'));

          return Padding(
            padding: const EdgeInsets.symmetric(horizontal: 6),
            child: AnimatedContainer(
              duration: const Duration(milliseconds: 250),
              width: 36,
              height: 36,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: isSelected ? const Color(0xFF00F0FF) : Colors.transparent,
                boxShadow: isSelected
                    ? [
                        BoxShadow(
                          color: const Color(0xFF00F0FF).withOpacity(0.6),
                          blurRadius: 12,
                          spreadRadius: 2,
                        ),
                      ]
                    : [],
              ),
              alignment: Alignment.center,
              child: Text(
                g,
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w900,
                  color: isSelected ? const Color(0xFF0B1017) : const Color(0xFF718096),
                ),
              ),
            ),
          );
        }).toList(),
      ),
    );
  }
}
