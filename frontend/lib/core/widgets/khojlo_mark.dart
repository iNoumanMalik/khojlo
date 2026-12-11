import 'package:material_ui/material_ui.dart';

import '../theme/app_colors.dart';

/// The Khojlo logo, the K-window, drawn from `docs/brand/mark/khojlo-mark.svg` so it's
/// sharp at any size. (The launch animation draws its own moving copy.)
class KhojloMark extends StatelessWidget {
  const KhojloMark({super.key, this.width = 26});
  final double width;

  @override
  Widget build(BuildContext context) => CustomPaint(
    size: Size(width, width * 140 / 130),
    painter: const _MarkPainter(),
  );
}

class _MarkPainter extends CustomPainter {
  const _MarkPainter();

  @override
  void paint(Canvas canvas, Size size) {
    canvas.scale(size.width / 130);
    canvas.translate(-35, -25); // the SVG's viewBox starts at (35, 25)
    const tile = Rect.fromLTWH(35, 25, 130, 140);
    canvas.clipRRect(RRect.fromRectAndRadius(tile, const Radius.circular(30)));
    canvas.drawRect(tile, Paint()..color = AppColors.ink);

    final gold = Paint()..color = AppColors.gold;
    canvas.drawRect(const Rect.fromLTWH(35, 25, 130, 26), gold);
    for (var x = 51.25; x < 165; x += 32.5) {
      canvas.drawRect(
        Rect.fromLTWH(x, 25, 16.25, 26),
        Paint()..color = AppColors.cream,
      );
    }
    final scallops = Path()..moveTo(35, 51);
    for (var i = 0; i < 8; i++) {
      scallops.relativeQuadraticBezierTo(8.125, 12, 16.25, 0);
    }
    canvas.drawPath(scallops, gold);

    const window = Rect.fromLTWH(66, 72, 68, 76);
    canvas.drawRRect(
      RRect.fromRectAndRadius(window, const Radius.circular(8)),
      Paint()
        ..shader = const RadialGradient(
          colors: [Color(0xFFF6D48A), AppColors.gold, Color(0xFFC98A22)],
          stops: [0, 0.7, 1],
        ).createShader(window),
    );
    canvas.drawPath(
      Path()
        ..moveTo(88, 72)
        ..lineTo(88, 148)
        ..moveTo(88, 112)
        ..lineTo(134, 72)
        ..moveTo(88, 112)
        ..lineTo(134, 148),
      Paint()
        ..color = AppColors.ink
        ..style = PaintingStyle.stroke
        ..strokeWidth = 7,
    );
  }

  @override
  bool shouldRepaint(_MarkPainter old) => false;
}
