import 'package:flutter/material.dart';

class SafetyStatusCard extends StatelessWidget {
  final String driveMode;
  final bool emergencyStop;
  final int latencyMs;
  final String connectionStatus;

  const SafetyStatusCard({
    Key? key,
    required this.driveMode,
    required this.emergencyStop,
    required this.latencyMs,
    required this.connectionStatus,
  }) : super(key: key);

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: const Color(0xFF131A26),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(
          color: emergencyStop ? const Color(0xFFFF2A55) : const Color(0xFF1F2B3E),
          width: emergencyStop ? 2.5 : 1.5,
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Row(
                children: [
                  Container(
                    width: 10,
                    height: 10,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: emergencyStop
                          ? const Color(0xFFFF2A55)
                          : const Color(0xFF00FF88),
                      boxShadow: [
                        BoxShadow(
                          color: (emergencyStop
                                  ? const Color(0xFFFF2A55)
                                  : const Color(0xFF00FF88))
                              .withOpacity(0.8),
                          blurRadius: 8,
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  Text(
                    emergencyStop ? 'E-STOP TRIGGERED' : 'SAFETY SYSTEM NOMINAL',
                    style: TextStyle(
                      color: emergencyStop
                          ? const Color(0xFFFF2A55)
                          : const Color(0xFF00FF88),
                      fontSize: 12,
                      fontWeight: FontWeight.w800,
                      letterSpacing: 1.0,
                    ),
                  ),
                ],
              ),
              // Latency badge
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
                decoration: BoxDecoration(
                  color: const Color(0xFF1B2332),
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Row(
                  children: [
                    Icon(
                      Icons.network_check,
                      size: 14,
                      color: latencyMs < 50
                          ? const Color(0xFF00FF88)
                          : const Color(0xFFFFB800),
                    ),
                    const SizedBox(width: 4),
                    Text(
                      '${latencyMs}ms',
                      style: TextStyle(
                        color: latencyMs < 50
                            ? const Color(0xFF00FF88)
                            : const Color(0xFFFFB800),
                        fontSize: 11,
                        fontFamily: 'monospace',
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
          const SizedBox(height: 10),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'DBW MODE',
                    style: TextStyle(color: Colors.white38, fontSize: 10, fontWeight: FontWeight.w600),
                  ),
                  Text(
                    driveMode.toUpperCase(),
                    style: const TextStyle(
                      color: Colors.white,
                      fontSize: 14,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ],
              ),
              Column(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  const Text(
                    'EDGE LINK',
                    style: TextStyle(color: Colors.white38, fontSize: 10, fontWeight: FontWeight.w600),
                  ),
                  Text(
                    connectionStatus,
                    style: TextStyle(
                      color: connectionStatus.contains('Live') || connectionStatus.contains('Connected')
                          ? const Color(0xFF00F0FF)
                          : const Color(0xFFFFB800),
                      fontSize: 13,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ],
              ),
            ],
          ),
        ],
      ),
    );
  }
}
