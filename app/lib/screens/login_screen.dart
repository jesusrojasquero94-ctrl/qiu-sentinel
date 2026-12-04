import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';
import 'package:flutter/services.dart';

import '../services/api_client.dart';
import '../services/app_controller.dart';
import '../theme/brand.dart';
import '../widgets/sentinel_logo.dart';

/// Pantalla de inicio de sesión. En pantallas anchas muestra el panel de marca a la izquierda.
class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key, required this.app});

  final AppController app;

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: Brand.navy,
      body: LayoutBuilder(builder: (context, c) {
        final wide = c.maxWidth >= 960;
        if (wide) {
          return Row(children: [
            const Expanded(child: BrandPanel()),
            SizedBox(
              width: math.min(560, c.maxWidth * 0.46),
              child: ColoredBox(
                color: Brand.night,
                child: SafeArea(child: Center(child: _scroll(LoginForm(app: widget.app, showLogo: false)))),
              ),
            ),
          ]);
        }
        return DecoratedBox(
          decoration: const BoxDecoration(
            gradient: LinearGradient(
                begin: Alignment.topCenter, end: Alignment.bottomCenter, colors: [Brand.navy, Brand.night]),
          ),
          child: SafeArea(child: Center(child: _scroll(LoginForm(app: widget.app, showLogo: true)))),
        );
      }),
    );
  }

  Widget _scroll(Widget child) => SingleChildScrollView(
        padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 32),
        child: ConstrainedBox(constraints: const BoxConstraints(maxWidth: 420), child: child),
      );
}

// --------------------------------------------------------------------------- formulario

class LoginForm extends StatefulWidget {
  const LoginForm({super.key, required this.app, required this.showLogo});

  final AppController app;
  final bool showLogo;

  @override
  State<LoginForm> createState() => _LoginFormState();
}

enum _ServerState { checking, online, offline }

class _LoginFormState extends State<LoginForm> with SingleTickerProviderStateMixin {
  final _formKey = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _password = TextEditingController();
  final _passwordFocus = FocusNode();
  late final AnimationController _intro =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 700))..forward();

  bool _obscure = true;
  bool _remember = true;
  bool _loading = false;
  String? _error;

  _ServerState _server = _ServerState.checking;
  String? _storeName;
  bool _demo = false;

  static final _emailRe = RegExp(r'^[^\s@]+@[^\s@]+\.[^\s@]{2,}$');

  @override
  void initState() {
    super.initState();
    _email.text = widget.app.rememberedEmail ?? '';
    _remember = widget.app.rememberedEmail != null || _email.text.isEmpty;
    _checkServer();
  }

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    _passwordFocus.dispose();
    _intro.dispose();
    super.dispose();
  }

  Future<void> _checkServer() async {
    setState(() => _server = _ServerState.checking);
    try {
      final info = await SentinelApi(baseUrl: widget.app.server).health();
      if (!mounted) return;
      setState(() {
        _server = _ServerState.online;
        _storeName = info['store_name'] as String? ?? info['store'] as String?;
        _demo = info['demo'] == true;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() => _server = _ServerState.offline);
    }
  }

  Future<void> _submit() async {
    FocusScope.of(context).unfocus();
    setState(() => _error = null);
    if (!(_formKey.currentState?.validate() ?? false)) return;
    setState(() => _loading = true);
    try {
      await widget.app.signIn(_email.text, _password.text, remember: _remember);
      TextInput.finishAutofillContext();
      // la navegación la hace el contenedor al cambiar la sesión
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() => _error = e.message);
      _password.clear();
      _passwordFocus.requestFocus();
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _fillDemo() {
    _email.text = 'demo@qiuagency.com';
    _password.text = 'Sentinel2026';
    setState(() => _error = null);
  }

  Future<void> _openServerSheet() async {
    final changed = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Brand.surface,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
      builder: (_) => ServerSheet(app: widget.app),
    );
    if (changed == true) _checkServer();
  }

  void _forgot() {
    showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: Brand.surface,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(Brand.radius)),
        title: const Text('¿Olvidaste tu contraseña?', style: TextStyle(fontFamily: Brand.display, fontSize: 19)),
        content: const Text(
          'Por seguridad, las contraseñas las restablece el administrador de QIU Sentinel de tu tienda. '
          'Escríbele o contacta a soporte de Qiu Agency y te enviarán una contraseña temporal.',
          style: TextStyle(color: Brand.mist, height: 1.5),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Entendido')),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context).textTheme;
    final fade = CurvedAnimation(parent: _intro, curve: Curves.easeOutCubic);
    return FadeTransition(
      opacity: fade,
      child: SlideTransition(
        position: Tween(begin: const Offset(0, 0.04), end: Offset.zero).animate(fade),
        child: Form(
          key: _formKey,
          child: AutofillGroup(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                if (widget.showLogo) ...[
                  const Align(alignment: Alignment.centerLeft, child: SentinelLogo(height: 44)),
                  const SizedBox(height: 40),
                ],
                Text('Inicia sesión', style: t.headlineSmall),
                const SizedBox(height: 8),
                Text('Entra al panel de alertas de tu tienda.', style: t.bodyMedium),
                const SizedBox(height: 22),
                _ServerChip(state: _server, storeName: _storeName, url: widget.app.server, onTap: _openServerSheet),
                const SizedBox(height: 22),
                AnimatedSize(
                  duration: const Duration(milliseconds: 220),
                  curve: Curves.easeOut,
                  child: _error == null
                      ? const SizedBox(width: double.infinity)
                      : Padding(padding: const EdgeInsets.only(bottom: 18), child: _ErrorBanner(_error!)),
                ),
                TextFormField(
                  controller: _email,
                  enabled: !_loading,
                  keyboardType: TextInputType.emailAddress,
                  textInputAction: TextInputAction.next,
                  autofillHints: const [AutofillHints.username, AutofillHints.email],
                  autocorrect: false,
                  enableSuggestions: false,
                  style: const TextStyle(color: Brand.white, fontSize: 15.5),
                  decoration: const InputDecoration(
                    labelText: 'Correo',
                    hintText: 'nombre@tienda.com',
                    prefixIcon: Icon(Icons.alternate_email_rounded, size: 20),
                  ),
                  validator: (v) {
                    final s = (v ?? '').trim();
                    if (s.isEmpty) return 'Escribe tu correo.';
                    if (!_emailRe.hasMatch(s)) {
                      return 'Revisa el formato del correo.';
                    }
                    return null;
                  },
                  onFieldSubmitted: (_) => _passwordFocus.requestFocus(),
                ),
                const SizedBox(height: 14),
                TextFormField(
                  controller: _password,
                  focusNode: _passwordFocus,
                  enabled: !_loading,
                  obscureText: _obscure,
                  textInputAction: TextInputAction.done,
                  autofillHints: const [AutofillHints.password],
                  style: const TextStyle(color: Brand.white, fontSize: 15.5),
                  decoration: InputDecoration(
                    labelText: 'Contraseña',
                    prefixIcon: const Icon(Icons.lock_outline_rounded, size: 20),
                    suffixIcon: IconButton(
                      tooltip: _obscure ? 'Mostrar contraseña' : 'Ocultar contraseña',
                      icon: Icon(_obscure ? Icons.visibility_outlined : Icons.visibility_off_outlined, size: 20),
                      onPressed: () => setState(() => _obscure = !_obscure),
                    ),
                  ),
                  validator: (v) => (v ?? '').isEmpty ? 'Escribe tu contraseña.' : null,
                  onFieldSubmitted: (_) => _submit(),
                ),
                const SizedBox(height: 10),
                Wrap(
                  alignment: WrapAlignment.spaceBetween,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  runSpacing: 4,
                  children: [
                    InkWell(
                      borderRadius: BorderRadius.circular(6),
                      onTap: _loading ? null : () => setState(() => _remember = !_remember),
                      child: Padding(
                        padding: const EdgeInsets.only(right: 8),
                        child: Row(mainAxisSize: MainAxisSize.min, children: [
                          Checkbox(
                            value: _remember,
                            onChanged: _loading ? null : (v) => setState(() => _remember = v ?? false),
                            materialTapTargetSize: MaterialTapTargetSize.shrinkWrap,
                            visualDensity: VisualDensity.compact,
                          ),
                          const Text('Recordarme', style: TextStyle(color: Brand.mist, fontSize: 14)),
                        ]),
                      ),
                    ),
                    TextButton(onPressed: _forgot, child: const Text('¿Olvidaste tu contraseña?')),
                  ],
                ),
                const SizedBox(height: 18),
                FilledButton(
                  onPressed: _loading || _server == _ServerState.offline ? null : _submit,
                  child: AnimatedSwitcher(
                    duration: const Duration(milliseconds: 180),
                    child: _loading
                        ? const SizedBox.square(
                            key: ValueKey('l'),
                            dimension: 22,
                            child: CircularProgressIndicator(strokeWidth: 2.4, color: Brand.navy),
                          )
                        : const Text('Iniciar sesión', key: ValueKey('t')),
                  ),
                ),
                if (_demo) ...[
                  const SizedBox(height: 16),
                  _DemoHint(onFill: _loading ? null : _fillDemo),
                ],
                const SizedBox(height: 36),
                const _Footer(),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class _ServerChip extends StatelessWidget {
  const _ServerChip({required this.state, required this.storeName, required this.url, required this.onTap});

  final _ServerState state;
  final String? storeName;
  final String url;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final (Color dot, String title) = switch (state) {
      _ServerState.checking => (Brand.steel, 'Conectando…'),
      _ServerState.online => (Brand.ok, storeName ?? 'Servidor conectado'),
      _ServerState.offline => (Brand.critical, 'Servidor sin conexión'),
    };
    final host = url.replaceFirst(RegExp(r'^https?://'), '');
    return Material(
      color: Brand.surface,
      borderRadius: BorderRadius.circular(Brand.radiusSmall),
      child: InkWell(
        borderRadius: BorderRadius.circular(Brand.radiusSmall),
        onTap: onTap,
        child: Container(
          padding: const EdgeInsets.fromLTRB(14, 12, 10, 12),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(Brand.radiusSmall),
            border: Border.all(color: state == _ServerState.offline ? Brand.critical : Brand.line),
          ),
          child: Row(children: [
            _StatusDot(color: dot, pulsing: state == _ServerState.checking),
            const SizedBox(width: 12),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(title,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(fontFamily: Brand.display, color: Brand.white, fontWeight: FontWeight.w600, fontSize: 14)),
                const SizedBox(height: 2),
                Text(host,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(color: Brand.steel, fontSize: 12.5)),
              ]),
            ),
            const Text('Cambiar', style: TextStyle(fontFamily: Brand.display, color: Brand.blueLight, fontWeight: FontWeight.w500, fontSize: 13.5)),
            const Icon(Icons.chevron_right_rounded, color: Brand.blueLight, size: 20),
          ]),
        ),
      ),
    );
  }
}

class _StatusDot extends StatefulWidget {
  const _StatusDot({required this.color, required this.pulsing});

  final Color color;
  final bool pulsing;

  @override
  State<_StatusDot> createState() => _StatusDotState();
}

class _StatusDotState extends State<_StatusDot> with SingleTickerProviderStateMixin {
  late final AnimationController _c = AnimationController(vsync: this, duration: const Duration(milliseconds: 900));

  @override
  void initState() {
    super.initState();
    if (widget.pulsing) _c.repeat(reverse: true);
  }

  @override
  void didUpdateWidget(_StatusDot old) {
    super.didUpdateWidget(old);
    if (widget.pulsing && !_c.isAnimating) {
      _c.repeat(reverse: true);
    } else if (!widget.pulsing) {
      _c.value = 1;
      _c.stop();
    }
  }

  @override
  void dispose() {
    _c.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => FadeTransition(
        opacity: Tween(begin: 0.35, end: 1.0).animate(_c),
        child: Container(
          width: 10,
          height: 10,
          decoration: BoxDecoration(color: widget.color, shape: BoxShape.circle),
        ),
      );
}

class _ErrorBanner extends StatelessWidget {
  const _ErrorBanner(this.message);

  final String message;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      liveRegion: true,
      child: Container(
        width: double.infinity,
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: Brand.critical16,
          borderRadius: BorderRadius.circular(Brand.radiusSmall),
          border: Border.all(color: Brand.critical),
        ),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          const Icon(Icons.error_outline_rounded, color: Brand.critical, size: 20),
          const SizedBox(width: 10),
          Expanded(child: Text(message, style: const TextStyle(color: Brand.white, fontSize: 14, height: 1.4))),
        ]),
      ),
    );
  }
}

class _DemoHint extends StatelessWidget {
  const _DemoHint({required this.onFill});

  final VoidCallback? onFill;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.fromLTRB(14, 12, 6, 12),
      decoration: BoxDecoration(
        color: Brand.amber16,
        borderRadius: BorderRadius.circular(Brand.radiusSmall),
      ),
      child: Row(children: [
        const Icon(Icons.science_outlined, color: Brand.amber, size: 20),
        const SizedBox(width: 10),
        const Expanded(
          child: Text.rich(
            TextSpan(children: [
              TextSpan(text: 'Servidor en modo demo. ', style: TextStyle(fontFamily: Brand.display, fontWeight: FontWeight.w600, color: Brand.white)),
              TextSpan(text: 'demo@qiuagency.com · Sentinel2026'),
            ]),
            style: TextStyle(color: Brand.mist, fontSize: 13, height: 1.4),
          ),
        ),
        TextButton(onPressed: onFill, child: const Text('Usar')),
      ]),
    );
  }
}

class _Footer extends StatelessWidget {
  const _Footer();

  @override
  Widget build(BuildContext context) {
    return const Column(children: [
      Row(mainAxisAlignment: MainAxisAlignment.center, children: [
        Icon(Icons.shield_outlined, size: 15, color: Brand.steel),
        SizedBox(width: 6),
        Flexible(
          child: Text('Conexión cifrada · Cada alerta la revisa una persona',
              textAlign: TextAlign.center, style: TextStyle(color: Brand.steel, fontSize: 12.5)),
        ),
      ]),
      SizedBox(height: 8),
      Text('Qiu Agency · Qiu Capital Group, C.A. · RIF J-50880192-0',
          textAlign: TextAlign.center, style: TextStyle(color: Brand.steel, fontSize: 12)),
    ]);
  }
}

// --------------------------------------------------------------------------- servidor

class ServerSheet extends StatefulWidget {
  const ServerSheet({super.key, required this.app});

  final AppController app;

  @override
  State<ServerSheet> createState() => _ServerSheetState();
}

class _ServerSheetState extends State<ServerSheet> {
  late final _url = TextEditingController(text: widget.app.server);
  bool _testing = false;
  String? _error;

  @override
  void dispose() {
    _url.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    setState(() {
      _testing = true;
      _error = null;
    });
    try {
      await widget.app.setServer(_url.text);
      if (mounted) Navigator.pop(context, true);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _testing = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context).textTheme;
    return Padding(
      padding: EdgeInsets.fromLTRB(24, 12, 24, 24 + MediaQuery.viewInsetsOf(context).bottom),
      child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        Center(
          child: Container(
              width: 40, height: 4, decoration: BoxDecoration(color: Brand.line, borderRadius: BorderRadius.circular(2))),
        ),
        const SizedBox(height: 20),
        Text('Servidor de la tienda', style: t.titleMedium),
        const SizedBox(height: 6),
        Text('La dirección del equipo donde corre QIU Sentinel en tu tienda o en la central.', style: t.bodyMedium),
        const SizedBox(height: 18),
        TextField(
          controller: _url,
          autofocus: true,
          keyboardType: TextInputType.url,
          autocorrect: false,
          style: const TextStyle(color: Brand.white),
          decoration: InputDecoration(
            labelText: 'Dirección',
            hintText: '192.168.1.10:8080 o sentinel.mitienda.com',
            prefixIcon: const Icon(Icons.dns_outlined, size: 20),
            errorText: _error,
            errorMaxLines: 3,
          ),
          onSubmitted: (_) => _save(),
        ),
        const SizedBox(height: 18),
        FilledButton(
          onPressed: _testing ? null : _save,
          child: _testing
              ? const SizedBox.square(dimension: 22, child: CircularProgressIndicator(strokeWidth: 2.4, color: Brand.navy))
              : const Text('Probar y guardar'),
        ),
      ]),
    );
  }
}

// --------------------------------------------------------------------------- panel de marca

class BrandPanel extends StatefulWidget {
  const BrandPanel({super.key});

  @override
  State<BrandPanel> createState() => _BrandPanelState();
}

class _BrandPanelState extends State<BrandPanel> with SingleTickerProviderStateMixin {
  late final AnimationController _scan =
      AnimationController(vsync: this, duration: const Duration(seconds: 6))..repeat();

  @override
  void dispose() {
    _scan.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = Theme.of(context).textTheme;
    return DecoratedBox(
      decoration: const BoxDecoration(color: Brand.night),
      child: Stack(fit: StackFit.expand, children: [
        // Imagen de referencia (generada con Higgsfield): farmacia con cámara domo y autopago.
        Image.asset(
          'assets/images/farmacia-autopago.webp',
          fit: BoxFit.cover,
          alignment: const Alignment(0.35, 0),
          excludeFromSemantics: true,
          errorBuilder: (_, _, _) => const SizedBox.shrink(),
        ),
        const DecoratedBox(
          decoration: BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.centerLeft,
              end: Alignment.centerRight,
              colors: [Color(0xF20E2236), Color(0xD9163049), Color(0x99163049)],
              stops: [0, 0.55, 1],
            ),
          ),
        ),
        const DecoratedBox(
          decoration: BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.bottomCenter,
              end: Alignment.topCenter,
              colors: [Color(0xE60E2236), Color(0x000E2236)],
              stops: [0, 0.6],
            ),
          ),
        ),
        RepaintBoundary(
          child: AnimatedBuilder(
            animation: _scan,
            builder: (_, _) => CustomPaint(painter: _ScanPainter(_scan.value)),
          ),
        ),
        SafeArea(
          child: LayoutBuilder(
            builder: (context, c) => SingleChildScrollView(
              padding: const EdgeInsets.fromLTRB(56, 48, 56, 40),
              child: ConstrainedBox(
                constraints: BoxConstraints(minHeight: math.max(0.0, c.maxHeight - 88)),
                child: IntrinsicHeight(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    const SentinelLogo(height: 44),
                    const Spacer(),
                    const SizedBox(height: 40),
                    ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: 520),
                      child: Text('Tus cámaras ya graban todo.\nSentinel las hace entender.', style: t.displaySmall),
                    ),
                    const SizedBox(height: 18),
                    ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: 470),
                      child: Text(
                        'Prevención de pérdidas y analítica operativa con visión artificial, sobre el CCTV que ya tienes.',
                        style: t.bodyMedium?.copyWith(fontSize: 16),
                      ),
                    ),
                    const SizedBox(height: 32),
                    const _Feature(icon: Icons.notifications_active_outlined, text: 'Alertas de ocultamiento, autopago y salida'),
                    const _Feature(icon: Icons.fact_check_outlined, text: 'Una persona confirma cada alerta antes de actuar'),
                    const _Feature(icon: Icons.savings_outlined, text: 'El dinero recuperado, medido cada día'),
                    const Spacer(),
                    const SizedBox(height: 24),
                    Text('© ${DateTime.now().year} Qiu Capital Group, C.A. · RIF J-50880192-0',
                        style: const TextStyle(color: Brand.steel, fontSize: 12.5)),
                  ]),
                ),
              ),
            ),
          ),
        ),
      ]),
    );
  }
}

class _Feature extends StatelessWidget {
  const _Feature({required this.icon, required this.text});

  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 14),
        child: Row(children: [
          Container(
            width: 34,
            height: 34,
            decoration: BoxDecoration(color: Brand.blue20, borderRadius: BorderRadius.circular(9)),
            child: Icon(icon, size: 18, color: Brand.blueLight),
          ),
          const SizedBox(width: 14),
          Flexible(child: Text(text, style: const TextStyle(color: Brand.white, fontSize: 15))),
        ]),
      );
}

/// Fondo animado: retícula tenue, una caja de detección que sigue un recorrido y una línea de escaneo.
class _ScanPainter extends CustomPainter {
  _ScanPainter(this.t);

  final double t;

  @override
  void paint(Canvas canvas, Size size) {
    final grid = Paint()
      ..color = const Color(0x0DFFFFFF)
      ..strokeWidth = 1;
    const step = 48.0;
    for (double x = 0; x < size.width; x += step) {
      canvas.drawLine(Offset(x, 0), Offset(x, size.height), grid);
    }
    for (double y = 0; y < size.height; y += step) {
      canvas.drawLine(Offset(0, y), Offset(size.width, y), grid);
    }

    // línea de escaneo
    final y = size.height * t;
    final scan = Paint()
      ..shader = const LinearGradient(colors: [Color(0x004087BA), Color(0x554087BA), Color(0x004087BA)])
          .createShader(Rect.fromLTWH(0, y - 1, size.width, 2));
    canvas.drawRect(Rect.fromLTWH(0, y - 1, size.width, 2), scan);

    // caja de detección que recorre la parte superior derecha
    final a = t * 2 * math.pi;
    final w = math.min(size.width * 0.16, 150.0), h = math.min(size.height * 0.16, 130.0);
    final cx = size.width - w * 0.5 - 48 - 18 * (1 + math.cos(a));
    final cy = 48 + h * 0.5 + 24 + 14 * (1 + math.sin(a * 2));
    final box = Rect.fromCenter(center: Offset(cx, cy), width: w, height: h);
    final corner = Paint()
      ..color = const Color(0x994087BA)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 3
      ..strokeCap = StrokeCap.round;
    final l = math.min(w, h) * 0.22;
    for (final (p, dx, dy) in [
      (box.topLeft, 1.0, 1.0),
      (box.topRight, -1.0, 1.0),
      (box.bottomLeft, 1.0, -1.0),
      (box.bottomRight, -1.0, -1.0),
    ]) {
      canvas.drawLine(p, p + Offset(dx * l, 0), corner);
      canvas.drawLine(p, p + Offset(0, dy * l), corner);
    }
    final blink = (math.sin(a * 6) + 1) / 2;
    canvas.drawCircle(box.center, 5, Paint()..color = Brand.amber.withAlpha((120 + 135 * blink).round()));
    final label = TextPainter(
      text: const TextSpan(
          text: 'persona · 0.94', style: TextStyle(color: Color(0xCC8CBBE0), fontSize: 11, fontFamily: Brand.text)),
      textDirection: TextDirection.ltr,
    )..layout();
    label.paint(canvas, box.topLeft + Offset(0, -label.height - 6));
  }

  @override
  bool shouldRepaint(_ScanPainter old) => old.t != t;
}
