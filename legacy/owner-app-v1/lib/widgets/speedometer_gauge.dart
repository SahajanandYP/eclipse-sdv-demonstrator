import 'dart:math';
import 'package:flutter/material.dart';

class SpeedometerGauge extends StatelessWidget {
  final double speed;
  final double maxSpeed;

  const SpeedometerGauge({
    Key? key,
    required this.speed,
    this.maxSpeed = 120.0,
  }) : super(key: key);

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final size = min(constraints.maxWidth, constraints.maxHeight);
        return SizedBox(
          width: size,
          height: size,
          child: CustomPaint(
            painter: _SpeedometerPainter(
              speed: speed.clamp(0.0, maxSpeed),
              maxSpeed: maxSpeed,
            ),
            child: Center(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    speed.toStringAsFixed(1),
                    style: TextStyle(
                      fontSize: size * 0.22,
                      fontWeight: FontWeight.w900,
                      color: Colors.white,
                      fontFamily: 'monospace',
                      shadows: [
                        Shadow(
                          color: const Color(0xFF00F0FF).withOpacity(0.8),
                          blurRadius: 16,
                        ),
                      ],
                    ),
                  ),
                  Text(
                    'KM / H',
                    style: TextStyle(
                      fontSize: size * 0.055,
                      fontWeight: FontWeight.w700,
                      color: const Color(0xFF00F0FF),
                      letterSpacing: 2.5,
                    ),
                  ),
                ],
              ),
            ),
          ),
        );
      },
    );
  }
}

class _SpeedometerPainter extends CustomPainter {
  final double speed;
  final double maxSpeed;

  _SpeedometerPainter({required this.speed, required this.maxSpeed});

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2);
    final radius = size.width / 2 * 0.85;

    const startAngle = 135.0 * (pi / 180.0);
    const sweepAngle = 270.0 * (pi / 180.0);

    // 1. Background Arc Track
    final bgPaint = Paint()
      ..color = const Color(0xFF1B2332)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 14.0
      ..strokeCap = StrokeCap.round;

    canvas.drawArc(
      Rect.fromCircle(center: center, radius: radius),
      startAngle,
      sweepAngle,
      false,
      bgPaint,
    );

    // 2. Active Speed Sweep Arc (Gradient Cyan to Amber/Red)
    final progress = (speed / maxSpeed).clamp(0.0, 1.0);
    final activeSweep = sweepAngle * progress;

    if (activeSweep > 0.001) {
      final activePaint = Paint()
        ..shader = SweepGradient(
          startAngle: startAngle,
          endAngle: startAngle + sweepAngle,
          colors: const [
            Color(0xFF00F0FF),
            Color(0xFF00A3FF),
            Color(0xFFFFB800),
            Color(0xFFFF2A55),
          ],
          stops: const [0.0, 0.5, 0.85, 1.0],
          transform: GradientRotation(startAngle),
        ).createShader(Rect.fromCircle(center: center, radius: radius))
        ..style = PaintingStyle.stroke
        ..strokeWidth = 14.0
        ..strokeCap = StrokeCap.round;

      // Glow effect
      final glowPaint = Paint()
        ..color = const Color(0xFF00F0FF).withOpacity(0.3)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 22.0
        ..strokeCap = StrokeCap.round
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 10);

      canvas.drawArc(
        Rect.fromCircle(center: center, radius: radius),
        startAngle,
        activeSweep,
        false,
        glowPaint,
      );

      canvas.drawArc(
        Rect.fromCircle(center: center, radius: radius),
        startAngle,
        activeSweep,
        false,
        activePaint,
      );
    }

    // 3. Tick Marks
    final tickPaint = Paint()
      ..color = const Color(0xFF4A5568)
      ..strokeWidth = 2.0;

    final majorTickPaint = Paint()
      ..color = Colors.white70
      ..strokeWidth = 3.0;

    const totalTicks = 24;
    for (int i = 0; i <= totalTicks; i++) {
      final angle = startAngle + (sweepAngle / totalTicks) * i;
      final isMajor = i % 4 == 0;
      final tickLen = isMajor ? 14.0 : 8.0;
      final p = isMajor ? majorTickPaint : tickPaint;

      final startPoint = Offset(
        center.dx + (radius - 12) * cos(angle),
        center.dy + (radius - 12) * sin(angle),
      );
      final endPoint = Offset(
        center.dx + (radius - 12 - tickLen) * cos(angle),
        center.dy + (radius - 12 - tickLen) * sin(angle),
      );
      canvas.drawLine(startPoint, endPoint, p);
    }
  }

  @override
  bool shouldRepaint(covariant _SpeedometerPainter oldDelegate) {
    return oldDelegate.speed != speed || oldDelegate.maxSpeed != maxSpeed;
  }
}
