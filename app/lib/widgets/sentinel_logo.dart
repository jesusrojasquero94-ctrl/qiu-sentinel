import 'package:material_ui/material_ui.dart';

import '../theme/brand.dart';

/// Símbolo de Qiu Sentinel en vector, con la geometría exacta del manual de marca
/// (retícula de 100 u; el área útil va de 6 a 94):
/// esquinas de visor, escudo y ojo entrelazados, iris amarillo QIU y punto blanco.
class SentinelSymbol extends StatelessWidget {
  const SentinelSymbol({
    super.key,
    this.size = 48,
    this.color = Brand.blue,
    this.irisColor = Brand.amber,
    this.dotColor = Brand.white,
    this.progress = 1,
    this.pulse = 0,
  });

  final double size;
  final Color color;
  final Color irisColor;
  final Color dotColor;

  /// 0→1: animación de arranque (las esquinas entran, el ojo se abre, el iris se enciende).
  final double progress;

  /// 0→1: halo del iris.
  final double pulse;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      label: 'Qiu Sentinel',
      image: true,
      child: SizedBox.square(
        dimension: size,
        child: CustomPaint(painter: _SymbolPainter(color, irisColor, dotColor, progress, pulse)),
      ),
    );
  }
}

class _SymbolPainter extends CustomPainter {
  _SymbolPainter(this.color, this.iris, this.dot, this.progress, this.pulse);

  final Color color, iris, dot;
  final double progress, pulse;

  static const sw = 6.4; // trazo de escudo y ojo
  static const gap = 2.6; // separación en los cruces

  static final Path shield = Path()
    ..moveTo(50, 13)
    ..lineTo(74, 22.5)
    ..lineTo(74, 50)
    ..quadraticBezierTo(74, 74, 50, 88)
    ..quadraticBezierTo(26, 74, 26, 50)
    ..lineTo(26, 22.5)
    ..close();

  static final Path eye = Path()
    ..moveTo(10, 50)
    ..quadraticBezierTo(50, 11, 90, 50)
    ..quadraticBezierTo(50, 89, 10, 50)
    ..close();

  static Path brackets(double inset) {
    const a = 6.0, b = 94.0, l = 15.0, h = 2.3;
    final i = inset;
    return Path()
      ..moveTo(a + l - i, a + h - i)
      ..lineTo(a + h - i, a + h - i)
      ..lineTo(a + h - i, a + l - i)
      ..moveTo(b - l + i, a + h - i)
      ..lineTo(b - h + i, a + h - i)
      ..lineTo(b - h + i, a + l - i)
      ..moveTo(a + h - i, b - l + i)
      ..lineTo(a + h - i, b - h + i)
      ..lineTo(a + l - i, b - h + i)
      ..moveTo(b - h + i, b - l + i)
      ..lineTo(b - h + i, b - h + i)
      ..lineTo(b - l + i, b - h + i);
  }

  @override
  void paint(Canvas canvas, Size size) {
    final s = size.width / 88.0;
    canvas.save();
    canvas.scale(s);
    canvas.translate(-6, -6);

    double seg(double from, double to) => ((progress - from) / (to - from)).clamp(0.0, 1.0);
    final pBr = Curves.easeOutCubic.transform(seg(0, 0.45));
    final pBody = Curves.easeOutCubic.transform(seg(0.15, 0.7));
    final pIris = Curves.easeOutBack.transform(seg(0.5, 1));

    Paint stroke(StrokeJoin join) => Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = sw
      ..strokeJoin = join
      ..strokeMiterLimit = 10;

    // esquinas de visor: entran desde fuera
    canvas.drawPath(
      brackets(10 * (1 - pBr)),
      Paint()
        ..color = color.withAlpha((255 * pBr).round())
        ..style = PaintingStyle.stroke
        ..strokeWidth = 4.6
        ..strokeJoin = StrokeJoin.miter,
    );

    if (pBody > 0) {
      canvas.save();
      // el ojo se abre en vertical desde la línea central
      canvas.translate(0, 50);
      canvas.scale(1, 0.2 + 0.8 * pBody);
      canvas.translate(0, -50);
      // escudo con un corte donde lo cruza el ojo (capa propia para que el fondo siga transparente)
      canvas.saveLayer(const Rect.fromLTWH(0, 0, 100, 100), Paint());
      canvas.drawPath(shield, stroke(StrokeJoin.round));
      canvas.drawPath(
        eye,
        Paint()
          ..blendMode = BlendMode.clear
          ..style = PaintingStyle.stroke
          ..strokeWidth = sw + 2 * gap
          ..strokeJoin = StrokeJoin.round,
      );
      canvas.restore();
      canvas.drawPath(eye, stroke(StrokeJoin.miter));
      canvas.restore();
    }

    if (pulse > 0) {
      canvas.drawCircle(
          const Offset(50, 50), 11.6 + 12 * pulse, Paint()..color = iris.withAlpha((80 * (1 - pulse)).round()));
    }
    if (pIris > 0) {
      canvas.drawCircle(const Offset(50, 50), 11.6 * pIris, Paint()..color = iris);
      canvas.drawCircle(const Offset(54.6, 45.4), 3.5 * pIris, Paint()..color = dot);
    }
    canvas.restore();
  }

  @override
  bool shouldRepaint(_SymbolPainter old) =>
      old.progress != progress || old.pulse != pulse || old.color != color || old.iris != iris || old.dot != dot;
}

/// Palabra «Qiu Sentinel»: «Qiu» en Montserrat ExtraBold (como la marca madre) y
/// «Sentinel» en Questrial, con la misma altura de minúsculas.
class SentinelWordmark extends StatelessWidget {
  const SentinelWordmark({super.key, this.fontSize = 24, this.color = Brand.white});

  final double fontSize;
  final Color color;

  @override
  Widget build(BuildContext context) {
    return Text.rich(
      TextSpan(children: [
        TextSpan(
          text: 'Qiu',
          style: TextStyle(
              fontFamily: Brand.display, fontWeight: FontWeight.w800, fontSize: fontSize, letterSpacing: -fontSize * 0.01),
        ),
        TextSpan(text: ' ', style: TextStyle(fontFamily: Brand.text, fontSize: fontSize * 0.5)),
        TextSpan(
          text: 'Sentinel',
          style: TextStyle(fontFamily: Brand.text, fontWeight: FontWeight.w400, fontSize: fontSize * xHeightRatio),
        ),
      ]),
      style: TextStyle(color: color, height: 1),
      textScaler: TextScaler.noScaling,
    );
  }

  /// Relación de tamaños para que «Sentinel» tenga la misma altura de minúsculas que «Qiu».
  static const xHeightRatio = 0.542 / 0.500;
}

/// Logotipo horizontal: símbolo + palabra.
class SentinelLogo extends StatelessWidget {
  const SentinelLogo({super.key, this.height = 40, this.onLight = false});

  final double height;
  final bool onLight;

  @override
  Widget build(BuildContext context) {
    // en el manual la altura de mayúsculas de «Qiu» es 0.36 × la altura del símbolo; Montserrat cap = 0.70 em
    final fontSize = height * 0.36 / 0.70;
    return Row(mainAxisSize: MainAxisSize.min, children: [
      SentinelSymbol(size: height),
      SizedBox(width: height * 0.22),
      SentinelWordmark(fontSize: fontSize, color: onLight ? Brand.black : Brand.white),
    ]);
  }
}
