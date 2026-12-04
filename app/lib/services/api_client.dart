import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import '../models/models.dart';

/// Error con un mensaje listo para mostrar al usuario.
class ApiException implements Exception {
  const ApiException(this.message, {this.status});

  final String message;
  final int? status;

  bool get unauthorized => status == 401;

  @override
  String toString() => message;
}

/// Cliente HTTP de la API de QIU Sentinel (el servidor que corre en la tienda o en la central).
class SentinelApi {
  SentinelApi({required String baseUrl, this.token, http.Client? client})
      : baseUrl = normalize(baseUrl),
        _client = client ?? clientFactory();

  /// Cliente HTTP por defecto. Las pruebas lo cambian por un MockClient.
  static http.Client Function() clientFactory = http.Client.new;

  final String baseUrl;
  final String? token;
  final http.Client _client;

  static const timeout = Duration(seconds: 12);

  /// Acepta «192.168.1.10:8080», «sentinel.tienda.com» o una URL completa.
  static String normalize(String raw) {
    var url = raw.trim();
    if (url.isEmpty) return url;
    if (!url.startsWith(RegExp(r'https?://'))) {
      final local = RegExp(r'^(localhost|127\.|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)').hasMatch(url);
      url = '${local ? 'http' : 'https'}://$url';
    }
    while (url.endsWith('/')) {
      url = url.substring(0, url.length - 1);
    }
    return url;
  }

  SentinelApi withToken(String? t) => SentinelApi(baseUrl: baseUrl, token: t, client: _client);

  Map<String, String> get _headers => {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        if (token != null) 'Authorization': 'Bearer $token',
      };

  Future<dynamic> _send(String method, String path, {Object? body}) async {
    final uri = Uri.parse('$baseUrl$path');
    http.Response res;
    try {
      final req = switch (method) {
        'POST' => _client.post(uri, headers: _headers, body: body == null ? null : jsonEncode(body)),
        _ => _client.get(uri, headers: _headers),
      };
      res = await req.timeout(timeout);
    } on TimeoutException {
      throw const ApiException('El servidor no respondió a tiempo. Revisa la conexión de la tienda.');
    } catch (_) {
      throw const ApiException('No pudimos conectar con el servidor. Verifica la dirección y tu red.');
    }
    dynamic data;
    try {
      data = res.body.isEmpty ? null : jsonDecode(utf8.decode(res.bodyBytes));
    } catch (_) {
      data = null;
    }
    if (res.statusCode >= 200 && res.statusCode < 300) return data;
    final detail = data is Map && data['detail'] is String ? data['detail'] as String : null;
    throw ApiException(
      detail ??
          switch (res.statusCode) {
            401 => 'Tu sesión venció. Inicia sesión de nuevo.',
            404 => 'Esta dirección no parece un servidor de QIU Sentinel.',
            429 => 'Demasiados intentos. Espera unos minutos.',
            _ => 'El servidor respondió con un error (${res.statusCode}).',
          },
      status: res.statusCode,
    );
  }

  /// Comprueba que la dirección es un servidor Sentinel. Devuelve {store_name, demo, version}.
  Future<Map<String, dynamic>> health() async {
    final d = await _send('GET', '/health');
    if (d is! Map || d['ok'] != true) {
      throw const ApiException('Esta dirección no parece un servidor de QIU Sentinel.');
    }
    return Map<String, dynamic>.from(d);
  }

  Future<Session> login(String email, String password) async {
    final d = await _send('POST', '/auth/login', body: {'email': email.trim(), 'password': password});
    return Session.fromLogin(Map<String, dynamic>.from(d as Map));
  }

  Future<void> me() => _send('GET', '/auth/me');

  Future<List<SentinelAlert>> alerts() async {
    final d = await _send('GET', '/alerts?limit=200') as List;
    final list = d.map((e) => SentinelAlert.fromJson(Map<String, dynamic>.from(e as Map))).toList();
    // primero lo pendiente, luego lo más grave, luego lo más reciente
    list.sort((a, b) {
      if (a.pending != b.pending) return a.pending ? -1 : 1;
      final sev = b.severity.index.compareTo(a.severity.index);
      return sev != 0 ? sev : b.time.compareTo(a.time);
    });
    return list;
  }

  Future<void> review(int id, {required bool confirm, required String reviewer, double recovered = 0}) => _send(
        'POST',
        '/alerts/$id/review',
        body: {'status': confirm ? 'confirmada' : 'descartada', 'reviewer': reviewer, 'recovered_value': recovered},
      );

  Future<Map<String, dynamic>> savings() async => Map<String, dynamic>.from(await _send('GET', '/savings') as Map);

  Future<void> loadDemo() => _send('POST', '/demo/run');
}
