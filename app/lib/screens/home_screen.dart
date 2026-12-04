import 'dart:async';

import 'package:material_ui/material_ui.dart';

import '../models/models.dart';
import '../services/api_client.dart';
import '../services/app_controller.dart';
import '../theme/brand.dart';
import '../widgets/sentinel_logo.dart';

/// Panel del operador: resumen del día y alertas para confirmar o descartar.
class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key, required this.app});

  final AppController app;

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  List<SentinelAlert> _alerts = const [];
  Map<String, dynamic>? _real;
  bool _loading = true;
  bool _onlyPending = true;
  String? _error;
  Timer? _timer;
  final Set<int> _busy = {};

  Session get _session => widget.app.session!;

  @override
  void initState() {
    super.initState();
    _load();
    _timer = Timer.periodic(const Duration(seconds: 15), (_) => _load(silent: true));
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  Future<void> _load({bool silent = false}) async {
    if (!silent) setState(() => _loading = true);
    try {
      final api = widget.app.api;
      final results = await Future.wait([api.alerts(), api.savings()]);
      if (!mounted) return;
      setState(() {
        _alerts = results[0] as List<SentinelAlert>;
        _real = (results[1] as Map<String, dynamic>)['real'] as Map<String, dynamic>?;
        _error = null;
      });
    } on ApiException catch (e) {
      if (e.unauthorized) {
        await widget.app.signOut();
        return;
      }
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _review(SentinelAlert a, bool confirm) async {
    setState(() => _busy.add(a.id));
    try {
      await widget.app.api.review(a.id, confirm: confirm, reviewer: _session.user.name, recovered: confirm ? a.valueAtRisk : 0);
      await _load(silent: true);
      if (mounted) {
        final msg = a.operational
            ? 'Alerta marcada como atendida.'
            : !confirm
                ? 'Alerta descartada como falsa alarma.'
                : a.valueAtRisk > 0
                    ? 'Alerta confirmada: ${_money(a.valueAtRisk)} se suman al dinero recuperado.'
                    : 'Alerta confirmada.';
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(msg)));
      }
    } on ApiException catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
      }
    } finally {
      if (mounted) setState(() => _busy.remove(a.id));
    }
  }

  Future<void> _loadDemo() async {
    try {
      await widget.app.api.loadDemo();
      await _load();
    } on ApiException catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
      }
    }
  }

  String _money(num v) => '${_session.store.currency == 'USD' ? r'$' : '${_session.store.currency} '}${v.toStringAsFixed(2)}';

  @override
  Widget build(BuildContext context) {
    final visible = _onlyPending ? _alerts.where((a) => a.pending).toList() : _alerts;
    final pending = _alerts.where((a) => a.pending).length;
    final wide = MediaQuery.sizeOf(context).width >= 760;
    return Scaffold(
      appBar: AppBar(
        backgroundColor: Brand.navy,
        surfaceTintColor: Colors.transparent,
        toolbarHeight: 68,
        titleSpacing: 20,
        title: Row(children: [
          const SentinelLogo(height: 34),
          if (wide) ...[
            const SizedBox(width: 18),
            Container(width: 1, height: 22, color: Brand.line),
            const SizedBox(width: 18),
            Flexible(
              child: Text(_session.store.name,
                  overflow: TextOverflow.ellipsis, style: const TextStyle(color: Brand.mist, fontSize: 15)),
            ),
          ],
          if (_session.demo) ...[
            const SizedBox(width: 12),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
              decoration: BoxDecoration(color: Brand.amber16, borderRadius: BorderRadius.circular(6)),
              child: const Text('DEMO',
                  style: TextStyle(fontFamily: Brand.display, color: Brand.amber, fontSize: 11, fontWeight: FontWeight.w600, letterSpacing: 0.8)),
            ),
          ],
        ]),
        actions: [
          IconButton(tooltip: 'Actualizar', onPressed: _load, icon: const Icon(Icons.refresh_rounded)),
          _UserMenu(user: _session.user, onSignOut: () => widget.app.signOut()),
          const SizedBox(width: 12),
        ],
        bottom: const PreferredSize(preferredSize: Size.fromHeight(1), child: Divider()),
      ),
      body: RefreshIndicator(
        onRefresh: _load,
        color: Brand.amber,
        child: CustomScrollView(slivers: [
          SliverPadding(
            padding: const EdgeInsets.fromLTRB(20, 24, 20, 8),
            sliver: SliverToBoxAdapter(
              child: Center(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 980),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text('Hola, ${_session.user.name.split(' ').first}',
                        style: Theme.of(context).textTheme.headlineSmall),
                    const SizedBox(height: 6),
                    Text(
                      pending == 0
                          ? 'No hay alertas pendientes. Todo en orden.'
                          : 'Tienes $pending ${pending == 1 ? 'alerta pendiente' : 'alertas pendientes'} de revisar.',
                      style: Theme.of(context).textTheme.bodyMedium,
                    ),
                    const SizedBox(height: 20),
                    LayoutBuilder(builder: (context, c) {
                      final cols = c.maxWidth >= 680 ? 4 : 2;
                      final w = (c.maxWidth - 12 * (cols - 1)) / cols;
                      final kpis = [
                        _Kpi(label: 'Pendientes', value: '$pending', accent: pending > 0 ? Brand.amber : Brand.ok),
                        _Kpi(label: 'Recuperado', value: _money((_real?['recuperado'] as num?) ?? 0), accent: Brand.ok),
                        _Kpi(
                          label: 'Precisión',
                          value: _real?['precision'] == null
                              ? '—'
                              : '${((_real!['precision'] as num) * 100).toStringAsFixed(0)} %',
                          accent: Brand.blueLight,
                        ),
                        _Kpi(
                          label: 'En riesgo',
                          value: _money((_real?['en_riesgo_pendiente'] as num?) ?? 0),
                          accent: Brand.critical,
                        ),
                      ];
                      return Wrap(
                        spacing: 12,
                        runSpacing: 12,
                        children: [for (final k in kpis) SizedBox(width: w, child: k)],
                      );
                    }),
                    const SizedBox(height: 26),
                    Row(children: [
                      Text('Alertas', style: Theme.of(context).textTheme.titleMedium),
                      const Spacer(),
                      SegmentedButton<bool>(
                        segments: const [
                          ButtonSegment(value: true, label: Text('Pendientes')),
                          ButtonSegment(value: false, label: Text('Todas')),
                        ],
                        selected: {_onlyPending},
                        showSelectedIcon: false,
                        onSelectionChanged: (s) => setState(() => _onlyPending = s.first),
                        style: SegmentedButton.styleFrom(
                          selectedBackgroundColor: Brand.surfaceHigh,
                          selectedForegroundColor: Brand.white,
                          foregroundColor: Brand.steel,
                          side: const BorderSide(color: Brand.line),
                          visualDensity: VisualDensity.compact,
                        ),
                      ),
                    ]),
                    const SizedBox(height: 12),
                    if (_error != null)
                      Padding(
                        padding: const EdgeInsets.only(bottom: 12),
                        child: Text(_error!, style: const TextStyle(color: Brand.critical)),
                      ),
                  ]),
                ),
              ),
            ),
          ),
          if (_loading && _alerts.isEmpty)
            const SliverFillRemaining(hasScrollBody: false, child: Center(child: CircularProgressIndicator()))
          else if (visible.isEmpty)
            SliverFillRemaining(
              hasScrollBody: false,
              child: _Empty(demo: _session.demo, onlyPending: _onlyPending, onLoadDemo: _loadDemo),
            )
          else
            SliverPadding(
              padding: const EdgeInsets.fromLTRB(20, 0, 20, 32),
              sliver: SliverList.separated(
                itemCount: visible.length,
                separatorBuilder: (_, _) => const SizedBox(height: 10),
                itemBuilder: (_, i) => Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 980),
                    child: _AlertCard(
                      alert: visible[i],
                      money: _money,
                      busy: _busy.contains(visible[i].id),
                      onReview: (ok) => _review(visible[i], ok),
                    ),
                  ),
                ),
              ),
            ),
        ]),
      ),
    );
  }
}

class _UserMenu extends StatelessWidget {
  const _UserMenu({required this.user, required this.onSignOut});

  final SentinelUser user;
  final VoidCallback onSignOut;

  @override
  Widget build(BuildContext context) {
    return PopupMenuButton<String>(
      tooltip: 'Cuenta',
      color: Brand.surface,
      offset: const Offset(0, 52),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(Brand.radiusSmall)),
      onSelected: (v) {
        if (v == 'out') onSignOut();
      },
      itemBuilder: (_) => [
        PopupMenuItem<String>(
          enabled: false,
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(user.name, style: const TextStyle(fontFamily: Brand.display, color: Brand.white, fontWeight: FontWeight.w600)),
            Text('${user.roleLabel} · ${user.email}', style: const TextStyle(color: Brand.steel, fontSize: 12.5)),
          ]),
        ),
        const PopupMenuDivider(),
        const PopupMenuItem<String>(
          value: 'out',
          child: Row(children: [
            Icon(Icons.logout_rounded, size: 18, color: Brand.mist),
            SizedBox(width: 10),
            Text('Cerrar sesión', style: TextStyle(color: Brand.white)),
          ]),
        ),
      ],
      child: CircleAvatar(
        radius: 18,
        backgroundColor: Brand.surfaceHigh,
        child: Text(user.initials,
            style: const TextStyle(color: Brand.white, fontFamily: Brand.display, fontWeight: FontWeight.w600, fontSize: 13)),
      ),
    );
  }
}

class _Kpi extends StatelessWidget {
  const _Kpi({required this.label, required this.value, required this.accent});

  final String label;
  final String value;
  final Color accent;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.fromLTRB(16, 14, 16, 16),
      decoration: BoxDecoration(
        color: Brand.surface,
        borderRadius: BorderRadius.circular(Brand.radius),
        border: Border.all(color: Brand.line),
      ),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          Container(width: 8, height: 8, decoration: BoxDecoration(color: accent, shape: BoxShape.circle)),
          const SizedBox(width: 8),
          Text(label, style: const TextStyle(color: Brand.steel, fontSize: 13)),
        ]),
        const SizedBox(height: 10),
        FittedBox(
          fit: BoxFit.scaleDown,
          alignment: Alignment.centerLeft,
          child: Text(value,
              maxLines: 1,
              style: const TextStyle(
                  color: Brand.white, fontFamily: Brand.display, fontWeight: FontWeight.w600, fontSize: 24, letterSpacing: -0.4)),
        ),
      ]),
    );
  }
}

class _AlertCard extends StatelessWidget {
  const _AlertCard({required this.alert, required this.money, required this.busy, required this.onReview});

  final SentinelAlert alert;
  final String Function(num) money;
  final bool busy;
  final ValueChanged<bool> onReview;

  Color get _color => switch (alert.severity) {
        AlertSeverity.high => Brand.critical,
        AlertSeverity.medium => Brand.amber,
        AlertSeverity.low => Brand.blueLight,
        AlertSeverity.info => Brand.steel,
      };

  String get _sevLabel => switch (alert.severity) {
        AlertSeverity.high => 'Alta',
        AlertSeverity.medium => 'Media',
        AlertSeverity.low => 'Baja',
        AlertSeverity.info => 'Operativa',
      };

  @override
  Widget build(BuildContext context) {
    final time = TimeOfDay.fromDateTime(alert.time).format(context);
    return Container(
      decoration: BoxDecoration(
        color: Brand.surface,
        borderRadius: BorderRadius.circular(Brand.radius),
        border: Border.all(color: alert.pending ? Brand.line : const Color(0x00000000)),
      ),
      clipBehavior: Clip.antiAlias,
      child: IntrinsicHeight(
        child: Row(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Container(width: 4, color: alert.pending ? _color : Brand.line),
          Expanded(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 14, 16, 14),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(children: [
                  _Chip(text: _sevLabel, color: _color),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(alert.title,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(fontFamily: Brand.display, color: Brand.white, fontWeight: FontWeight.w600, fontSize: 15.5)),
                  ),
                  if (alert.valueAtRisk > 0)
                    Text(money(alert.valueAtRisk),
                        style: const TextStyle(
                            color: Brand.white, fontFamily: Brand.display, fontWeight: FontWeight.w600, fontSize: 15)),
                ]),
                const SizedBox(height: 8),
                Text(alert.message, style: const TextStyle(color: Brand.mist, fontSize: 14, height: 1.4)),
                const SizedBox(height: 10),
                Row(children: [
                  const Icon(Icons.videocam_outlined, size: 15, color: Brand.steel),
                  const SizedBox(width: 5),
                  Expanded(
                    child: Text('${alert.camera} · $time · puntaje ${(alert.score * 100).round()}',
                        overflow: TextOverflow.ellipsis, style: const TextStyle(color: Brand.steel, fontSize: 12.5)),
                  ),
                  if (!alert.pending)
                    _Chip(
                      text: alert.operational ? 'Atendida' : (alert.confirmed ? 'Confirmada' : 'Descartada'),
                      color: alert.confirmed ? Brand.ok : Brand.steel,
                    ),
                ]),
                if (alert.pending) ...[
                  const SizedBox(height: 12),
                  Align(
                    alignment: Alignment.centerRight,
                    child: busy
                        ? const Padding(
                            padding: EdgeInsets.all(12),
                            child: SizedBox.square(dimension: 20, child: CircularProgressIndicator(strokeWidth: 2)),
                          )
                        : Wrap(spacing: 8, runSpacing: 8, alignment: WrapAlignment.end, children: [
                            if (alert.operational)
                              OutlinedButton.icon(
                                onPressed: () => onReview(true),
                                icon: const Icon(Icons.check_rounded, size: 18),
                                label: const Text('Atendida'),
                              )
                            else ...[
                              OutlinedButton(onPressed: () => onReview(false), child: const Text('Descartar')),
                              FilledButton(
                                style: FilledButton.styleFrom(minimumSize: const Size(120, 44)),
                                onPressed: () => onReview(true),
                                child: const Text('Confirmar'),
                              ),
                            ],
                          ]),
                  ),
                ],
              ]),
            ),
          ),
        ]),
      ),
    );
  }
}

class _Chip extends StatelessWidget {
  const _Chip({required this.text, required this.color});

  final String text;
  final Color color;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
        decoration: BoxDecoration(
          color: color.withAlpha(40),
          borderRadius: BorderRadius.circular(6),
        ),
        child: Text(text, style: TextStyle(fontFamily: Brand.display, color: color, fontSize: 12, fontWeight: FontWeight.w600)),
      );
}

class _Empty extends StatelessWidget {
  const _Empty({required this.demo, required this.onlyPending, required this.onLoadDemo});

  final bool demo;
  final bool onlyPending;
  final VoidCallback onLoadDemo;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.all(32),
      child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
        const SentinelSymbol(size: 56),
        const SizedBox(height: 18),
        Text(onlyPending ? 'Sin alertas pendientes' : 'Aún no hay alertas',
            style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 6),
        const Text('Las nuevas alertas aparecerán aquí en segundos.',
            textAlign: TextAlign.center, style: TextStyle(color: Brand.mist)),
        if (demo) ...[
          const SizedBox(height: 20),
          SizedBox(
            width: 240,
            child: OutlinedButton.icon(
              onPressed: onLoadDemo,
              icon: const Icon(Icons.play_arrow_rounded),
              label: const Text('Cargar tienda de demostración'),
            ),
          ),
        ],
      ]),
    );
  }
}
