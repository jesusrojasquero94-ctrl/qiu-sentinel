import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';

import 'screens/home_screen.dart';
import 'screens/login_screen.dart';
import 'screens/splash_screen.dart';
import 'services/app_controller.dart';
import 'theme/brand.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  SystemChrome.setSystemUIOverlayStyle(const SystemUiOverlayStyle(
    statusBarColor: Colors.transparent,
    statusBarIconBrightness: Brightness.light,
    systemNavigationBarColor: Brand.navy,
  ));
  runApp(SentinelApp(controller: AppController()));
}

class SentinelApp extends StatefulWidget {
  const SentinelApp({super.key, required this.controller});

  final AppController controller;

  @override
  State<SentinelApp> createState() => _SentinelAppState();
}

class _SentinelAppState extends State<SentinelApp> {
  bool _ready = false;

  @override
  void initState() {
    super.initState();
    _start();
  }

  Future<void> _start() async {
    // la animación de arranque dura al menos 1.2 s para que no parpadee
    await Future.wait([
      widget.controller.restore(),
      Future<void>.delayed(const Duration(milliseconds: 1200)),
    ]);
    if (mounted) setState(() => _ready = true);
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'QIU Sentinel',
      debugShowCheckedModeBanner: false,
      theme: Brand.theme(),
      home: ListenableBuilder(
        listenable: widget.controller,
        builder: (context, _) {
          final Widget page;
          if (!_ready) {
            page = const SplashScreen(key: ValueKey('splash'));
          } else if (widget.controller.signedIn) {
            page = HomeScreen(key: const ValueKey('home'), app: widget.controller);
          } else {
            page = LoginScreen(key: const ValueKey('login'), app: widget.controller);
          }
          return AnimatedSwitcher(
            duration: const Duration(milliseconds: 450),
            switchInCurve: Curves.easeOutCubic,
            switchOutCurve: Curves.easeInCubic,
            child: page,
          );
        },
      ),
    );
  }
}
