<p align="center">
  <img src="docs/assets/logo-qiu-sentinel.svg" alt="QIU Sentinel" height="96">
</p>

<p align="center">
  <b>Prevención de pérdidas y analítica operativa con visión artificial, sobre las cámaras que ya tienes.</b><br>
  <a href="https://sentinel.qiuagency.com">sentinel.qiuagency.com</a> ·
  <a href="#demo-en-2-minutos">Demo</a> ·
  <a href="#cómo-funciona">Cómo funciona</a> ·
  <a href="#integración-con-la-central-de-monitoreo">Integración</a> ·
  <a href="guides/privacidad.md">Privacidad</a>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/python-3.11%2B-4087BA">
  <img alt="Tests" src="https://img.shields.io/badge/pruebas-14%20aprobadas-3fb37f">
  <img alt="Estado" src="https://img.shields.io/badge/estado-MVP-F2A31E">
</p>

---

QIU Sentinel convierte un sistema de CCTV común en un sistema que **entiende lo que ve**. Detecta el ocultamiento de mercancía, los artículos que no se escanean en el autopago y las salidas sin pagar. También mide la operación (filas, tiempos por caja, puestos sin atender) y muestra **cuánto dinero recupera** el negocio.

Lo diseñamos pensando en cadenas de farmacias de gran formato con autopago y operación 24 horas. Funciona en **cualquier negocio** con anaqueles, cajas y una puerta: supermercados, tiendas de conveniencia, moda, ferreterías, licorerías, electrónica y depósitos.

## El recorrido

| | |
|---|---|
| <img src="docs/assets/readme/scroll-01-inicio.jpg" alt="Inicio"> | <img src="docs/assets/readme/scroll-02-ocultamiento.jpg" alt="Ocultamiento"> |
| **Tus cámaras ya graban todo.** Sentinel las hace entender. | **Pasillos:** un producto que entra al bolsillo y no a la cesta. |
| <img src="docs/assets/readme/scroll-03-autopago.jpg" alt="Autopago"> | <img src="docs/assets/readme/scroll-04-salida.jpg" alt="Salida"> |
| **Autopago:** lo que pasa por el escáner contra lo que se cobra. | **Salida:** aviso a la central antes de llegar a la puerta. |
| <img src="docs/assets/readme/scroll-05-operacion.jpg" alt="Operación"> | <img src="docs/assets/readme/scroll-06-ahorro.jpg" alt="Ahorro"> |
| **Operación:** filas, segundos por artículo, puestos sin atender. | **Resultado:** ahorro estimado y dinero recuperado. |

## Panel de la central

<img src="docs/assets/readme/panel-central.jpg" alt="Panel de la central de monitoreo">

Cada alerta trae puntaje, valor en riesgo y la ventana de video. El operador la **confirma o la descarta**; con eso el sistema calcula la precisión y el dinero recuperado real.

## Qué detecta

| Alerta | Cómo lo decide | Severidad |
|---|---|---|
| `posible_ocultamiento` | Un producto en mano deja de verse fuera de la cesta, el carrito o la caja. El puntaje sube en zonas de alto valor. | media / alta |
| `autopago_no_escaneado` | Al pagar, compara los artículos vistos pasar por el escáner con los cobrados en el punto de venta (descontando anulaciones). | alta |
| `autopago_evasion_escaner` | Un artículo llega al área de bolsas sin pasar por el escáner. | alta |
| `salida_sin_pagar` | Una persona que tomó mercancía entra a la zona de salida sin haber pasado por caja. | alta |
| `permanencia_zona_alto_valor` | Permanencia prolongada frente a anaqueles de alto valor. | baja |
| `cola_larga` | Más de N personas en la fila durante más de X segundos. | info |
| `coincidencia_lista_revision` | Módulo opcional, **apagado por defecto** (ver [privacidad](guides/privacidad.md)). | revisión humana |

**Métricas operativas por estación:** transacciones, artículos, segundos por artículo, artículos por minuto, tasa de anulación, ventas, filas promedio y máxima, y cobertura de puestos.

## Cómo funciona

<img src="docs/assets/arquitectura.svg" alt="Arquitectura">

1. **Conecta.** Lee las cámaras por RTSP/ONVIF y recibe los eventos del punto de venta.
2. **Detecta.** `vision.py` detecta personas y productos (YOLO con GPU, o HOG solo con CPU), `tracker.py` los sigue y `zones.py` sabe en qué zona está cada uno.
3. **Decide.** `rules.py` convierte los movimientos en alertas con puntaje y clip. Una persona revisa cada alerta.
4. **Mide.** `metrics.py` calcula la operación y `savings.py` el dinero recuperado y el ROI.

## Demo en 2 minutos

Sin cámaras ni GPU: un simulador recrea una tienda con 2 cámaras y 7 conductas (clientes honestos, ocultamiento, pase falso en el autopago, evasión del escáner, salida sin pagar, permanencia y fila larga).

```bash
git clone https://github.com/jesusrojasquero94-ctrl/qiu-sentinel.git
cd qiu-sentinel
pip install -r requirements.txt

python -m sentinel.simulate      # alertas, métricas y ahorro en la terminal
python -m pytest -q              # 14 pruebas
python -m sentinel               # panel en http://localhost:8080 → «Cargar demo»
```

Salida de la simulación:

```
09:02:00  [high  ] autopago_no_escaneado     cam-autopago  score=0.80  $ 14.00  4 artículos vistos vs 2 cobrados (2 sin escanear).
09:02:36  [high  ] posible_ocultamiento      cam-pasillo   score=0.85  $ 19.50  Producto dejó de verse mientras estaba en mano...
09:02:36  [high  ] autopago_evasion_escaner  cam-autopago  score=0.80  $  6.50  Artículo llevado a la bolsa sin pasar por el escáner.
09:02:56  [high  ] posible_ocultamiento      cam-pasillo   score=0.90  $ 19.50  Producto dejó de verse mientras estaba en mano...
09:02:59  [low   ] permanencia_zona_alto_valor cam-pasillo score=0.40           Permanencia prolongada en anaquel de alto valor.
09:03:39  [high  ] salida_sin_pagar          cam-pasillo   score=0.90           Persona se dirige a la salida con 2 artículo(s)...
09:04:20  [info  ] cola_larga                cam-autopago  score=0.90           7 personas en fila por más de 60 s: abrir otra caja.
```

Los clientes honestos y quien devuelve un producto al anaquel **no generan alertas**.

## Puesta en tienda

```bash
cp config/sentinel.example.yaml config/sentinel.yaml   # cámaras, zonas y supuestos de ahorro
cp .env.example .env                                   # credenciales RTSP, API key, webhook
docker compose -f deploy/docker-compose.yml up -d --build
```

- **Hardware sugerido:** mini PC con GPU NVIDIA o Jetson Orin para entre 8 y 16 cámaras con *substream* de 720p a 6–10 fps. Solo con CPU (detector HOG) sirve para pilotos con pocas cámaras.
- **Detector de productos:** `UltralyticsDetector(product_model="productos.pt")` usa un modelo entrenado con el catálogo del cliente. Sin él, usa clases genéricas de COCO.
- **Zonas:** los polígonos se dibujan en píxeles sobre cada cámara en `config/sentinel.yaml`.

## Integración con la central de monitoreo

Cada alerta sale por **webhook** (`alerts.webhook_url`) en este formato:

```json
{
  "source": "qiu-sentinel",
  "alert": {
    "id": 42, "kind": "autopago_no_escaneado", "severity": "high", "score": 0.8,
    "camera_id": "cam-autopago", "store_id": "tienda-001",
    "message": "Autopago SCO-1: 4 artículos vistos vs 2 cobrados (2 sin escanear).",
    "estimated_value": 14.0, "clip_start": 1796313671.0, "clip_end": 1796313728.0,
    "status": "pendiente"
  }
}
```

`clip_start` y `clip_end` sirven para pedir la grabación al VMS (Milestone, Genetec, Nx, NVR Hikvision/Dahua). Consulta la [guía de integración](guides/integracion.md).

| Endpoint | Uso |
|---|---|
| `GET /alerts` | Lista de alertas (filtro por `status`) |
| `POST /alerts/{id}/review` | Confirmar o descartar, con el valor recuperado |
| `POST /pos/events` | Eventos del punto de venta: `open`, `scan`, `void`, `pay` |
| `GET /metrics/ops` | Métricas por caja, filas y cobertura |
| `GET /savings` | Dinero recuperado real y proyección |
| `POST /savings/project` | Calculadora de ROI |
| `POST /demo/run` | Carga la simulación en el panel |

La documentación interactiva queda en `/docs`. Con `SENTINEL_API_KEY` definida, la API exige la cabecera `X-API-Key`.

## Ahorro y ROI

El panel separa siempre dos cifras:

- **Recuperado:** el valor de las alertas que un operador confirmó.
- **Prevenido (estimado):** `ventas × merma × % por robo × reducción esperada`, con supuestos editables en la configuración.

Con los supuestos por defecto (ventas de $150.000 al mes, 2 % de merma, 60 % de ella por robo, 40 % de reducción y un costo de $290 al mes), una tienda ahorraría **$720 al mes y $8.640 al año**, con un retorno de 148 % sobre el costo. Son estimaciones; la cifra real sale de las alertas confirmadas.

## Privacidad y uso responsable

- El video se procesa **dentro de la tienda**; solo salen alertas y métricas.
- **Ninguna alerta es una acusación.** Una persona revisa siempre antes de actuar.
- Las métricas de rendimiento son **por estación** (caja o puesto), no por persona identificada. El personal debe ser informado.
- El módulo de reincidentes viene **apagado**. Exige número de denuncia y base legal, guarda vectores (nunca fotos), aplica retención limitada y registra todo en una bitácora de auditoría. Revisa la [guía de privacidad](guides/privacidad.md) antes de activarlo.

## Estructura

```
sentinel/        motor: visión, seguimiento, zonas, reglas, métricas, ahorro, API, simulador
dashboard/       panel de la central (HTML, sin dependencias)
config/          configuración de ejemplo
deploy/          Dockerfile y docker-compose
docs/            sitio web (GitHub Pages → sentinel.qiuagency.com) y recursos gráficos
guides/          integración y privacidad
tests/           14 pruebas automatizadas
```

## Hoja de ruta

- Re-identificación entre cámaras para seguir a una persona del pasillo a la salida.
- Detector de gestos de mano en el autopago (pase falso por encima del escáner).
- Conectores nativos para Milestone (MIP SDK) y Genetec.
- Panel multi-tienda con ranking de pérdidas por sucursal.

---

<p align="center">
  <img src="docs/assets/symbol-qiu-sentinel.svg" height="36" alt=""><br>
  Desarrollado por <b>Qiu Agency</b> by <b>Qiu Capital Group, C.A.</b> · RIF J-50880192-0<br>
  © 2026 Qiu Capital Group, C.A. Todos los derechos reservados.
</p>
