/// Modelos de la API de QIU Sentinel.
class SentinelUser {
  const SentinelUser({required this.email, required this.name, required this.role});

  final String email;
  final String name;
  final String role;

  factory SentinelUser.fromJson(Map<String, dynamic> j) => SentinelUser(
        email: j['email'] as String? ?? '',
        name: j['name'] as String? ?? '',
        role: j['role'] as String? ?? 'operador',
      );

  Map<String, dynamic> toJson() => {'email': email, 'name': name, 'role': role};

  String get initials {
    final parts = name.trim().split(RegExp(r'\s+')).where((p) => p.isNotEmpty).toList();
    if (parts.isEmpty) return '?';
    if (parts.length == 1) {
      return parts.first.substring(0, 1).toUpperCase();
    }
    return (parts.first[0] + parts.last[0]).toUpperCase();
  }

  String get roleLabel => switch (role) {
        'admin' => 'Administrador',
        'supervisor' => 'Supervisor',
        _ => 'Operador',
      };
}

class StoreInfo {
  const StoreInfo({required this.id, required this.name, this.currency = 'USD'});

  final String id;
  final String name;
  final String currency;

  factory StoreInfo.fromJson(Map<String, dynamic> j) => StoreInfo(
        id: j['id'] as String? ?? '',
        name: j['name'] as String? ?? 'Tienda',
        currency: j['currency'] as String? ?? 'USD',
      );

  Map<String, dynamic> toJson() => {'id': id, 'name': name, 'currency': currency};
}

class Session {
  const Session({required this.token, required this.expiresAt, required this.user, required this.store, this.demo = false});

  final String token;
  final DateTime expiresAt;
  final SentinelUser user;
  final StoreInfo store;
  final bool demo;

  bool get isExpired => DateTime.now().isAfter(expiresAt);

  factory Session.fromLogin(Map<String, dynamic> j) => Session(
        token: j['token'] as String,
        expiresAt: DateTime.fromMillisecondsSinceEpoch((j['expires_at'] as num).toInt() * 1000),
        user: SentinelUser.fromJson(j['user'] as Map<String, dynamic>),
        store: StoreInfo.fromJson((j['store'] as Map<String, dynamic>?) ?? const {}),
        demo: j['demo'] as bool? ?? false,
      );

  Map<String, dynamic> toJson() => {
        'token': token,
        'expires_at': expiresAt.millisecondsSinceEpoch ~/ 1000,
        'user': user.toJson(),
        'store': store.toJson(),
        'demo': demo,
      };
}

enum AlertSeverity { info, low, medium, high }

class SentinelAlert {
  const SentinelAlert({
    required this.id,
    required this.type,
    required this.severity,
    required this.score,
    required this.camera,
    required this.message,
    required this.valueAtRisk,
    required this.status,
    required this.time,
  });

  final int id;
  final String type;
  final AlertSeverity severity;
  final double score;
  final String camera;
  final String message;
  final double valueAtRisk;
  final String status;
  final DateTime time;

  factory SentinelAlert.fromJson(Map<String, dynamic> j) {
    final ts = j['ts'];
    return SentinelAlert(
      id: (j['id'] as num).toInt(),
      type: j['kind'] as String? ?? 'alerta',
      severity: switch (j['severity']) {
        'high' => AlertSeverity.high,
        'medium' => AlertSeverity.medium,
        'low' => AlertSeverity.low,
        _ => AlertSeverity.info,
      },
      score: (j['score'] as num?)?.toDouble() ?? 0,
      camera: j['camera_id'] as String? ?? '',
      message: j['message'] as String? ?? '',
      valueAtRisk: (j['estimated_value'] as num?)?.toDouble() ?? 0,
      status: j['status'] as String? ?? 'pendiente',
      time: ts is num ? DateTime.fromMillisecondsSinceEpoch((ts * 1000).round()) : DateTime.now(),
    );
  }

  String get title => switch (type) {
        'posible_ocultamiento' => 'Posible ocultamiento',
        'autopago_no_escaneado' => 'Autopago: artículos sin escanear',
        'autopago_evasion_escaner' => 'Autopago: evasión del escáner',
        'salida_sin_pagar' => 'Salida sin pagar',
        'permanencia_zona_alto_valor' => 'Permanencia en alto valor',
        'cola_larga' => 'Fila larga',
        'coincidencia_lista_revision' => 'Coincidencia para revisión',
        _ => type.replaceAll('_', ' '),
      };

  bool get pending => status == 'pendiente';

  /// Alertas operativas (filas, cobertura): se marcan como atendidas, no se confirman como pérdida.
  bool get operational => severity == AlertSeverity.info;
  bool get confirmed => status == 'confirmada';
}
