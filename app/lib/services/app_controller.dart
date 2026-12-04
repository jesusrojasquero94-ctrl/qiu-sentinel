import 'package:flutter/foundation.dart';

import '../models/models.dart';
import 'api_client.dart';
import 'session_store.dart';

/// Estado global: servidor, sesión y cliente de API.
class AppController extends ChangeNotifier {
  AppController({SessionStore? store}) : _store = store ?? SessionStore();

  /// Servidor por defecto; se puede fijar al compilar:
  /// flutter build web --dart-define=SENTINEL_SERVER=https://sentinel.mitienda.com
  static const defaultServer = String.fromEnvironment('SENTINEL_SERVER', defaultValue: 'http://localhost:8080');

  final SessionStore _store;

  String server = defaultServer;
  Session? session;
  String? rememberedEmail;

  SentinelApi get api => SentinelApi(baseUrl: server, token: session?.token);

  bool get signedIn => session != null && !session!.isExpired;

  /// Carga servidor, correo recordado y sesión guardada; valida la sesión con el servidor.
  Future<void> restore() async {
    server = (await _store.readServer()) ?? defaultServer;
    rememberedEmail = await _store.readRememberedEmail();
    final saved = await _store.readSession();
    if (saved != null) {
      session = saved;
      try {
        await api.me();
      } on ApiException catch (e) {
        // sin conexión: se conserva la sesión local; sesión rechazada: se cierra
        if (e.unauthorized) await signOut(notify: false);
      }
    }
    notifyListeners();
  }

  Future<Map<String, dynamic>> setServer(String url) async {
    final normalized = SentinelApi.normalize(url);
    final info = await SentinelApi(baseUrl: normalized).health();
    server = normalized;
    await _store.saveServer(normalized);
    notifyListeners();
    return info;
  }

  Future<void> signIn(String email, String password, {required bool remember}) async {
    final s = await SentinelApi(baseUrl: server).login(email, password);
    session = s;
    await _store.saveSession(s);
    await _store.rememberEmail(remember ? email.trim().toLowerCase() : null);
    rememberedEmail = remember ? email.trim().toLowerCase() : null;
    notifyListeners();
  }

  Future<void> signOut({bool notify = true}) async {
    session = null;
    await _store.clearSession();
    if (notify) notifyListeners();
  }
}
