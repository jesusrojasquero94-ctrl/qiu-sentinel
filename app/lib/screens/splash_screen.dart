import 'package:material_ui/material_ui.dart';

import '../theme/brand.dart';
import '../widgets/sentinel_logo.dart';

/// Arranque: el símbolo se arma (las esquinas entran y el punto se enciende) mientras se restaura la sesión.
class SplashScreen extends StatefulWidget {
  const SplashScreen({super.key});

  @override
  State<SplashScreen> createState() => _SplashScreenState();
}

class _SplashScreenState extends State<SplashScreen> with TickerProviderStateMixin {
  late final AnimationController _build =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 900))..forward();
  late final AnimationController _pulse =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 1400));

  @override
  void initState() {
    super.initState();
    _build.addStatusListener((s) {
      if (s == AnimationStatus.completed && mounted) _pulse.repeat();
    });
  }

  @override
  void dispose() {
    _build.dispose();
    _pulse.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Brand.navy,
      body: Center(
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          AnimatedBuilder(
            animation: Listenable.merge([_build, _pulse]),
            builder: (_, _) => SentinelSymbol(size: 112, progress: _build.value, pulse: _pulse.value),
          ),
          const SizedBox(height: 28),
          FadeTransition(
            opacity: CurvedAnimation(parent: _build, curve: const Interval(0.5, 1, curve: Curves.easeOut)),
            child: const SentinelWordmark(fontSize: 28),
          ),
        ]),
      ),
    );
  }
}
