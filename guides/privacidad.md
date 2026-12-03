# Privacidad y uso responsable

QIU Sentinel trabaja con imágenes de personas. Este documento resume cómo está diseñado para reducir riesgos. **No es asesoría legal:** valida cada despliegue con un abogado del país donde opera la tienda.

## Principios que el código hace cumplir

1. **Procesamiento local.** El video se analiza en el equipo de la tienda. Solo salen alertas (texto, puntaje y ventana de tiempo) y métricas agregadas.
2. **Señal, no veredicto.** Toda alerta queda `pendiente` hasta que una persona la revisa. El sistema no bloquea puertas, no llama a nadie y no publica nada por su cuenta.
3. **Métricas por estación.** El rendimiento se mide por caja o puesto. Si el negocio cruza esos datos con su horario de turnos, debe informarlo al personal y usarlos para mejorar la operación, no como única base para sanciones.
4. **Lista de revisión apagada por defecto** (`watchlist.enabled: false`). Al activarla:
   - Solo se inscribe a alguien con un **número de denuncia o incidente formal** y una **base legal** escrita.
   - Se guardan **vectores numéricos**, nunca fotografías.
   - Cada inscripción **expira** (180 días por defecto) y se purga automáticamente.
   - Una coincidencia crea una alerta de **verificación humana**; nunca dispara una acción automática.
   - Cada inscripción, eliminación, purga y coincidencia queda en una **bitácora de auditoría**.

## Antes de activar en una tienda

- Coloca avisos visibles de videovigilancia con analítica.
- Define quién revisa las alertas y cómo se documenta cada decisión.
- Define el tiempo de retención de los clips.
- Informa al personal sobre las métricas operativas.
- Para la lista de revisión: obtén la evaluación legal correspondiente. En Colombia, los datos biométricos son **datos sensibles** según la Ley 1581 de 2012 y requieren autorización expresa y finalidad legítima. En Venezuela, considera los artículos 28 (habeas data) y 60 (privacidad) de la Constitución.
