import 'dart:math';
import 'package:flutter/material.dart';

class SpeedHistoryChart extends StatelessWidget {
  final List<double> history;
  final double maxSpeed;

  const SpeedHistoryChart({
    Key? key,
    required this.history,
    this.maxSpeed = 120.0,
  }) : super(key: key);

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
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
            children: const [
              Text(
                'SPEED TELEMETRY PROFILE (T - 30s)',
                style: TextStyle(
                  color: Colors.white70,
                  fontSize: 10,
                  fontWeight: FontWeight.w700,
                  letterSpacing: 1.0,
                ),
              ),
              Icon(Icons.show_chart, color: Color(0xFF00F0FF), size: 16),
            ],
          ),
          const SizedBox(height: 8),
          SizedBox(
            height: 48,
            width: double.infinity,
            child: CustomPaint(
              painter: _SpeedChartPainter(history: history, maxSpeed: maxSpeed),
            ),
          ),
        ],
      ),
    );
  }
}

class _SpeedChartPainter extends CustomPainter {
  final List<double> history;
  final double maxSpeed;

  _SpeedChartPainter({required this.history, required this.maxSpeed});

  @override
  void paint(Canvas canvas, Size size) {
    if (history.isEmpty) return;

    final bgGridPaint = Paint()
      ..color = const Color(0xFF1B2332)
      ..strokeWidth = 1.0;

    // Draw horizontal grid lines
    canvas.drawLine(Offset(0, size.height * 0.25), Offset(size.width, size.height * 0.25), bgGridPaint);
    canvas.drawLine(Offset(0, size.height * 0.5), Offset(size.width, size.height * 0.5), bgGridPaint);
    canvas.drawLine(Offset(0, size.height * 0.75), Offset(size.width, size.height * 0.75), bgGridPaint);

    final linePath = Path();
    final fillPath = Path();
    final stepX = size.width / (history.length - 1);

    for (int i = 0; i < history.length; i++) {
      final x = i * stepX;
      final normalizedY = (history[i] / maxSpeed).clamp(0.0, 1.0);
      final y = size.height - (normalizedY * size.height);

      if (i == 0) {
        linePath.moveTo(x, y);
        fillPath.moveTo(x, size.height);
        fillPath.lineTo(x, y);
      } else {
        linePath.lineTo(x, y);
        fillPath.lineTo(x, y);
      }
    }
    fillPath.lineTo(size.width, size.height);
    fillPath.close();

    // Gradient fill under curve
    final fillPaint = Paint()
      ..shader = LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [
          const Color(0xFF00F0FF).withOpacity(0.3),
          const Color(0xFF00F0FF).withOpacity(0.0),
        ],
      ).createShader(Rect.fromLTWH(0, 0, size.width, size.height));
    canvas.drawPath(fillPath, fillPaint);

    // Neon Line
    final linePaint = Paint()
      ..color = const Color(0xFF00F0FF)
      ..strokeWidth = 2.5
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;
    canvas.drawPath(linePath, linePaint);

    // Current point dot
    final lastX = size.width;
    final lastNormY = (history.last / maxSpeed).clamp(0.0, 1.0);
    final lastY = size.height - (lastNormY * size.height);
    final dotPaint = Paint()..color = Colors.white;
    canvas.drawCircle(Offset(lastX, lastY), 3.5, dotPaint);
  }

  @override
  bool shouldRepaint(covariant _SpeedChartPainter oldDelegate) => true;
}
