// Prueba de punta a punta de la app con un servidor simulado (respuestas reales de la API de Sentinel).
//   flutter test
import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';
import 'package:qiu_sentinel_app/main.dart';
import 'package:qiu_sentinel_app/services/api_client.dart';
import 'package:qiu_sentinel_app/services/app_controller.dart';
import 'package:qiu_sentinel_app/services/session_store.dart';

const fixture = r'''{"health": {"ok": true, "version": "0.1.0", "store": "store-001", "store_name": "Tienda Piloto", "demo": true, "cameras": []}, "login": {"token": "demo.token", "expires_at": 1796407006, "user": {"email": "demo@qiuagency.com", "name": "Operador Demo", "role": "supervisor"}, "store": {"id": "store-001", "name": "Tienda Piloto", "currency": "USD"}, "demo": true}, "alerts": [{"kind": "cola_larga", "severity": "info", "camera_id": "cam-autopago", "ts": 1796303060.0, "message": "7 personas en fila por más de 60 s: abrir otra caja.", "score": 0.9, "estimated_value": 0.0, "track_ids": [14, 15, 16, 17, 18, 19, 20], "clip_start": 1796303052.0, "clip_end": 1796303068.0, "store_id": "store-001", "status": "pendiente", "recovered_value": 0.0, "reviewer": null, "id": 7, "created_at": 1796363806.750678}, {"kind": "salida_sin_pagar", "severity": "high", "camera_id": "cam-pasillo", "ts": 1796303019.4, "message": "Persona se dirige a la salida con 2 artículo(s) (2 no visibles) sin pasar por caja.", "score": 0.9, "estimated_value": 0.0, "track_ids": [6], "clip_start": 1796303011.4, "clip_end": 1796303027.4, "store_id": "store-001", "status": "pendiente", "recovered_value": 0.0, "reviewer": null, "id": 6, "created_at": 1796363806.7400548}, {"kind": "permanencia_zona_alto_valor", "severity": "low", "camera_id": "cam-pasillo", "ts": 1796302979.6, "message": "Permanencia prolongada en anaquel de alto valor.", "score": 0.4, "estimated_value": 0.0, "track_ids": [6], "clip_start": 1796302971.6, "clip_end": 1796302987.6, "store_id": "store-001", "status": "pendiente", "recovered_value": 0.0, "reviewer": null, "id": 5, "created_at": 1796363806.7308364}, {"kind": "posible_ocultamiento", "severity": "high", "camera_id": "cam-pasillo", "ts": 1796302976.0, "message": "Producto dejó de verse mientras estaba en mano, fuera de cesta/carrito/caja.", "score": 0.9, "estimated_value": 19.5, "track_ids": [6, 8], "clip_start": 1796302968.0, "clip_end": 1796302984.0, "store_id": "store-001", "status": "pendiente", "recovered_value": 0.0, "reviewer": null, "id": 4, "created_at": 1796363806.7307637}, {"kind": "autopago_evasion_escaner", "severity": "high", "camera_id": "cam-autopago", "ts": 1796302956.6, "message": "Autopago SCO-1: artículo llevado a la bolsa sin pasar por el escáner.", "score": 0.8, "estimated_value": 6.5, "track_ids": [13], "clip_start": 1796302948.6, "clip_end": 1796302964.6, "store_id": "store-001", "status": "pendiente", "recovered_value": 0.0, "reviewer": null, "id": 2, "created_at": 1796363806.7262988}, {"kind": "posible_ocultamiento", "severity": "high", "camera_id": "cam-pasillo", "ts": 1796302956.0, "message": "Producto dejó de verse mientras estaba en mano, fuera de cesta/carrito/caja.", "score": 0.85, "estimated_value": 19.5, "track_ids": [6, 7], "clip_start": 1796302948.0, "clip_end": 1796302964.0, "store_id": "store-001", "status": "pendiente", "recovered_value": 0.0, "reviewer": null, "id": 3, "created_at": 1796363806.7269058}, {"kind": "autopago_no_escaneado", "severity": "high", "camera_id": "cam-autopago", "ts": 1796302920.0, "message": "Autopago SCO-1: 4 artículos vistos vs 2 cobrados (2 sin escanear).", "score": 0.8, "estimated_value": 14.0, "track_ids": [], "clip_start": 1796302871.0, "clip_end": 1796302928.0, "store_id": "store-001", "status": "pendiente", "recovered_value": 0.0, "reviewer": null, "id": 1, "created_at": 1796363806.7178824}], "savings": {"real": {"alertas_perdida": 5, "confirmadas": 0, "descartadas": 0, "pendientes": 5, "precision": null, "recuperado": 0, "en_riesgo_pendiente": 59.5, "recuperado_por_tipo": {}}, "proyectado": {"perdida_mensual_por_robo": 1800.0, "ahorro_mensual_estimado": 720.0, "costo_mensual": 290.0, "beneficio_neto_mensual": 430.0, "ahorro_anual_estimado": 8640.0, "roi_pct": 148.3, "meses_recuperacion": 0.4}}}''';

MockClient fakeServer({void Function(http.Request)? onRequest}) {
  final fx = jsonDecode(fixture) as Map<String, dynamic>;
  return MockClient((req) async {
    onRequest?.call(req);
    final path = req.url.path;
    Object? body;
    var status = 200;
    if (path == '/health') {
      body = fx['health'];
    } else if (path == '/auth/login') {
      final b = jsonDecode(req.body) as Map<String, dynamic>;
      if (b['email'] == 'demo@qiuagency.com' && b['password'] == 'Sentinel2026') {
        body = fx['login'];
      } else {
        status = 401;
        body = {'detail': 'Correo o contraseña incorrectos.'};
      }
    } else if (path == '/alerts') {
      body = fx['alerts'];
    } else if (path == '/savings') {
      body = fx['savings'];
    } else if (path.endsWith('/review')) {
      body = {'ok': true};
    } else {
      status = 404;
      body = {'detail': 'No encontrado'};
    }
    return http.Response.bytes(utf8.encode(jsonEncode(body)), status,
        headers: {'content-type': 'application/json; charset=utf-8'});
  });
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  FlutterSecureStorage.setMockInitialValues({});

  testWidgets('login con error, login correcto y revisión de una alerta', (tester) async {
    final requests = <String>[];
    SentinelApi.clientFactory = () => fakeServer(onRequest: (r) => requests.add('${r.method} ${r.url.path}'));
    tester.view.physicalSize = const Size(1400, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);

    await tester.pumpWidget(SentinelApp(controller: AppController(store: SessionStore())));
    await tester.pump(const Duration(milliseconds: 1300)); // arranque
    // el panel de marca tiene una animación continua: se avanza a mano en lugar de pumpAndSettle
    await tester.pump(const Duration(milliseconds: 500));
    await tester.pump(const Duration(milliseconds: 500));

    expect(find.text('Inicia sesión'), findsOneWidget);
    expect(find.text('Tienda Piloto'), findsOneWidget); // servidor conectado
    expect(find.textContaining('modo demo'), findsOneWidget);

    // contraseña incorrecta
    await tester.enterText(find.byType(TextFormField).at(0), 'demo@qiuagency.com');
    await tester.enterText(find.byType(TextFormField).at(1), 'mala');
    await tester.tap(find.text('Iniciar sesión'));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Correo o contraseña incorrectos.'), findsOneWidget);

    // credenciales correctas
    await tester.tap(find.text('Usar'));
    await tester.tap(find.text('Iniciar sesión'));
    await tester.pump(const Duration(milliseconds: 600));
    await tester.pump(const Duration(milliseconds: 600));
    expect(find.text('Hola, Operador'), findsOneWidget);
    expect(find.text('Salida sin pagar'), findsOneWidget);

    await tester.tap(find.text('Confirmar').first);
    await tester.pump(const Duration(milliseconds: 400));
    expect(requests.where((r) => r.endsWith('/review')), isNotEmpty);
  });

  test('normaliza direcciones de servidor', () {
    expect(SentinelApi.normalize('192.168.1.10:8080/'), 'http://192.168.1.10:8080');
    expect(SentinelApi.normalize('sentinel.mitienda.com'), 'https://sentinel.mitienda.com');
    expect(SentinelApi.normalize('https://x.com///'), 'https://x.com');
  });
}
