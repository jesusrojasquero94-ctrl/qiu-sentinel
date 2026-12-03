# Guía de integración

## 1. Cámaras

QIU Sentinel lee cualquier flujo que abra OpenCV/FFmpeg. Conviene usar el *substream* (720p) para no cargar el grabador.

| Marca | URL RTSP típica (substream) |
|---|---|
| Hikvision | `rtsp://USER:PASS@IP:554/Streaming/Channels/102` |
| Dahua | `rtsp://USER:PASS@IP:554/cam/realmonitor?channel=1&subtype=1` |
| Axis | `rtsp://USER:PASS@IP/axis-media/media.amp?resolution=1280x720` |
| Uniview | `rtsp://USER:PASS@IP:554/media/video2` |
| NVR (canal N) | según el fabricante; casi siempre expone un RTSP por canal |

Recomendaciones:
- **Autopago:** una cámara cenital sobre el escáner y el área de bolsas, de 10 a 12 fps.
- **Pasillos de alto valor:** cámara con vista al anaquel y a las manos, de 6 a 8 fps.
- **Salida:** una cámara que vea el último tramo hacia la puerta y, si es posible, la zona de cajas.
- Crea un **usuario de solo lectura** en el NVR para Sentinel.

## 2. Punto de venta

Envía los eventos de cada caja o autopago a `POST /pos/events`:

```bash
curl -X POST http://SENTINEL:8080/pos/events -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"lane":"SCO-1","ts":1796313671.2,"type":"scan","sku":"7591234567890","price":12.5}'
```

| `type` | Cuándo |
|---|---|
| `open` | inicio de la transacción |
| `scan` | cada artículo registrado |
| `void` | anulación de un artículo |
| `pay` / `close` | pago o cierre: dispara la conciliación video ↔ cobro |

El campo `lane` debe coincidir con el `lane` de las zonas `sco_scan` y `sco_bag` de esa caja. Si el punto de venta no tiene API, se puede leer su bitácora o la impresora fiscal con un pequeño adaptador.

## 3. Central de monitoreo

Configura `alerts.webhook_url`. Cada alerta llega como JSON con `clip_start` y `clip_end` (epoch en segundos) para pedir la grabación:

- **Milestone XProtect:** crear un *Analytics Event* y recibirlo por el MIP SDK o el *Event Server*; usar la ventana para marcar un *bookmark*.
- **Genetec Security Center:** recibir el webhook en un *plugin* o por la Web SDK y crear una *custom event*.
- **NVR Hikvision/Dahua:** usar la ventana para descargar el clip por ISAPI o por la HTTP API.
- **n8n, Make o Zapier:** reenviar la alerta a Telegram, WhatsApp, correo o una hoja de cálculo.

## 4. Revisión humana

El operador abre el clip, decide y registra el resultado:

```bash
curl -X POST http://SENTINEL:8080/alerts/42/review -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"status":"confirmada","reviewer":"operador-07","recovered_value":14}'
```

Ese registro alimenta la precisión del sistema y el dinero recuperado del panel.
