import 'dart:math';
import 'package:flutter/material.dart';

class SteeringWheelDial extends StatelessWidget {
  final double angle; // -500 to +500 degrees

  const SteeringWheelDial({Key? key, required this.angle}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    // Map -500..+500 to a normalized rotation angle (-pi..+pi)
    final rotationRad = (angle / 500.0) * pi;

    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: const Color(0xFF131A26),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: const Color(0xFF1F2B3E), width: 1.5),
      ),
      child: Column(
        children: [
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const Text(
                'STEERING ANGLE',
                style: TextStyle(
                  color: Colors.white70,
                  fontSize: 11,
                  fontWeight: FontWeight.w700,
                  letterSpacing: 1.1,
                ),
              ),
              Text(
                '${angle >= 0 ? "+" : ""}${angle.toStringAsFixed(1)}°',
                style: const TextStyle(
                  color: Color(0xFF00F0FF),
                  fontSize: 15,
                  fontWeight: FontWeight.w800,
                  fontFamily: 'monospace',
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          SizedBox(
            width: 80,
            height: 80,
            child: Transform.rotate(
              angle: rotationRad,
              child: CustomPaint(
                painter: _SteeringWheelPainter(),
              ),
            ),
          ),
          const SizedBox(height: 6),
          Text(
            angle.abs() < 2.0
                ? 'CENTER'
                : angle > 0
                    ? 'RIGHT TURN'
                    : 'LEFT TURN',
            style: TextStyle(
              color: angle.abs() < 2.0 ? Colors.white38 : const Color(0xFF00F0FF),
              fontSize: 10,
              fontWeight: FontWeight.w600,
              letterSpacing: 1.0,
            ),
          ),
        ],
      ),
    );
  }
}

class _SteeringWheelPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2);
    final radius = size.width / 2 * 0.9;

    // Outer wheel ring
    final ringPaint = Paint()
      ..color = const Color(0xFF2E384D)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 6.0;
    canvas.drawCircle(center, radius, ringPaint);

    // Top indicator notch (cyan)
    final notchPaint = Paint()
      ..color = const Color(0xFF00F0FF)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 6.0
      ..strokeCap = StrokeCap.round;
    canvas.drawArc(
      Rect.fromCircle(center: center, radius: radius),
      -pi / 2 - 0.2,
      0.4,
      false,
      notchPaint,
    );

    // Center hub
    final hubPaint = Paint()
      ..color = const Color(0xFF1B2332)
      ..style = PaintingStyle.fill;
    canvas.drawCircle(center, radius * 0.35, hubPaint);

    // Spokes
    final spokePaint = Paint()
      ..color = const Color(0xFF4A5568)
      ..strokeWidth = 3.5;
    // Left spoke
    canvas.drawLine(center, Offset(center.dx - radius + 3, center.dy), spokePaint);
    // Right spoke
    canvas.drawLine(center, Offset(center.dx + radius - 3, center.dy), spokePaint);
    // Bottom spoke
    canvas.drawLine(center, Offset(center.dx, center.dy + radius - 3), spokePaint);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
