# Qiu Sentinel · App del operador (Flutter)

App de Qiu Sentinel para el personal de la tienda y la central de monitoreo: **inicio de sesión**, alertas en vivo para confirmar o descartar, y el dinero recuperado del día. Usa la marca de QIU (azul #4087BA, amarillo #F2A31E, Montserrat y Questrial).

| Pantalla | Qué hace |
|---|---|
| Arranque | El símbolo se arma (esquinas de visor, escudo y ojo, iris) mientras se restaura la sesión guardada. |
| Inicio de sesión | Correo y contraseña, mostrar u ocultar, «Recordarme», ayuda para recuperar la contraseña, estado del servidor de la tienda y cambio de servidor. En pantallas anchas muestra el panel de marca a la izquierda. |
| Panel | Saludo, pendientes, dinero recuperado, precisión y valor en riesgo. Alertas ordenadas por gravedad: **Confirmar** o **Descartar**; las operativas (filas) se marcan como **Atendida**. Se actualiza cada 15 s. |

Requiere **Flutter 3.50 o superior** (usa `package:material_ui`). Probado en DartPad con Flutter 3.50.1 / Dart 3.14: compila sin avisos y el flujo de inicio de sesión → panel → revisión funciona.

## Ponerla en marcha

```bash
cd app
flutter create . --org com.qiuagency --project-name qiu_sentinel_app --platforms=android,ios,web
flutter pub get
flutter test                       # prueba de punta a punta con servidor simulado
flutter run -d chrome              # o un teléfono conectado
```

`flutter create .` solo agrega las carpetas de cada plataforma (android/, ios/, web/); no toca `lib/`.

Servidor por defecto: `http://localhost:8080`. Para fijar el de una tienda al compilar:

```bash
flutter build web --dart-define=SENTINEL_SERVER=https://sentinel.mitienda.com
flutter build apk --dart-define=SENTINEL_SERVER=http://192.168.1.10:8080
```

En la pantalla de inicio el operador también puede cambiarlo con **Cambiar**; la app comprueba que sea un servidor de Sentinel antes de guardarlo.

## Usuarios

El servidor (`python -m sentinel`) toma los usuarios de `config/sentinel.yaml`:

```yaml
users:
  - email: supervisor@tienda.com
    name: "Supervisor de prevención"
    role: supervisor              # operador | supervisor | admin
    password_hash: ${SENTINEL_SUPERVISOR_HASH}
```

El hash se crea con `python -m sentinel.auth hash`. Sin usuarios, el servidor queda en **modo demo** con la cuenta `demo@qiuagency.com` / `Sentinel2026`, y la app lo indica en pantalla.

## Seguridad

- Contraseñas con PBKDF2-SHA256 (600 000 iteraciones y sal por usuario); nunca se guardan en claro.
- Sesión con token firmado (HMAC-SHA256) que vence a las 12 h (`SENTINEL_SESSION_HOURS`).
- Tras 5 intentos fallidos el correo queda bloqueado 5 minutos.
- En el teléfono la sesión se guarda en el almacenamiento seguro del sistema (Keychain en iOS, Keystore en Android).
- Configura `SENTINEL_SECRET` en producción; sin él, las sesiones se invalidan al reiniciar el servidor.

## Estructura

```
lib/
  main.dart                    arranque y navegación según la sesión
  theme/brand.dart             colores y tipografía de la marca QIU
  widgets/sentinel_logo.dart   símbolo vectorial y logotipo (misma geometría que el manual)
  screens/                     splash, login, panel
  services/                    API, sesión segura y estado de la app
  models/models.dart           usuario, tienda, sesión y alertas
test/app_test.dart             prueba de punta a punta con respuestas reales de la API
assets/fonts/                  Montserrat y Questrial (licencia OFL)
assets/images/                 Imágenes de referencia generadas con Higgsfield
```

Qiu Agency · Qiu Capital Group, C.A. · RIF J-50880192-0
