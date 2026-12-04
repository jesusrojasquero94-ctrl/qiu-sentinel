import 'dart:convert';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../models/models.dart';

/// Guarda la sesión en el almacenamiento seguro del sistema (Keychain / Keystore / WebCrypto).
class SessionStore {
  SessionStore([FlutterSecureStorage? storage])
      : _s = storage ??
            const FlutterSecureStorage(
              aOptions: AndroidOptions(encryptedSharedPreferences: true),
              iOptions: IOSOptions(accessibility: KeychainAccessibility.first_unlock_this_device),
            );

  final FlutterSecureStorage _s;

  static const _kSession = 'qs.session';
  static const _kServer = 'qs.server';
  static const _kEmail = 'qs.remember_email';

  Future<Session?> readSession() async {
    try {
      final raw = await _s.read(key: _kSession);
      if (raw == null) return null;
      final s = Session.fromLogin(Map<String, dynamic>.from(jsonDecode(raw) as Map));
      return s.isExpired ? null : s;
    } catch (_) {
      return null;
    }
  }

  Future<void> saveSession(Session s) => _s.write(key: _kSession, value: jsonEncode(s.toJson()));

  Future<void> clearSession() => _s.delete(key: _kSession);

  Future<String?> readServer() => _s.read(key: _kServer);

  Future<void> saveServer(String url) => _s.write(key: _kServer, value: url);

  Future<String?> readRememberedEmail() => _s.read(key: _kEmail);

  Future<void> rememberEmail(String? email) =>
      email == null ? _s.delete(key: _kEmail) : _s.write(key: _kEmail, value: email);
}
