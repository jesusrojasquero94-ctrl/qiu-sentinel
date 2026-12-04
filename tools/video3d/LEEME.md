# Video 3D de la landing

Escena three.js de una farmacia de gran formato con foco en la zona de autopago.
Se renderiza fotograma a fotograma (30 fps, 15 s, 1920x1080) con Playwright y ffmpeg.

1. `npm i three@0.160.0` y copiar las fuentes de `app/assets/fonts` a `fonts/`.
2. `python3 render.py video 0 300 out/scene1.mp4` y `python3 render.py video 300 450 out/scene2.mp4 8766`.
3. Unir con el demuxer concat de ffmpeg y exportar 1080p y 720p a `docs/assets/video/`.
