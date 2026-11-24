# Referencia técnica

Verificá el entorno con `command -v python3 ffmpeg ffprobe` y `ffmpeg -hide_banner -encoders`. Podés consultar las opciones de la versión local con `ffmpeg -h encoder=libwebp`, `ffmpeg -h encoder=libx264` o `ffmpeg -h encoder=libvpx-vp9`.

## Parámetros

| Opción | Comportamiento |
| --- | --- |
| `--profile NOMBRE` / `--profiles ARCHIVO` | Carga parámetros iniciales de un JSON. Las opciones explícitas tienen precedencia. |
| `--format` | Debe coincidir con la extensión. Imagen y portada admiten WebP, JPEG y PNG. Video admite MP4 y WebM. |
| `--width`, `--height` | Límites proporcionales sin ampliar la imagen útil. Se corrige el aspecto de píxel y se redondea a dimensiones pares en video. |
| `--widths 480 960 1440` | Para imágenes, sustituye el ancho del perfil y agrega el sufijo de ancho solicitado. Omite tamaños efectivos duplicados. Conserva el límite de alto del perfil. |
| `--pad` / `--no-pad` | Con ancho y alto, centra el contenido en el lienzo. El fondo es negro, o transparente para imágenes con alfa en un formato compatible. |
| `--crop X Y W H --approve-crop` | Coordenadas en píxeles después de la autorrotación, desde la esquina superior izquierda. Aplicado antes del escalado. |
| `--start`, `--duration` | Segundos decimales. Inicio para video y portada, duración para video. La duración efectiva depende de las pistas y sus fotogramas. |
| `--fps`, `--bitrate` | FPS enteros, decimales o fracciones como `30000/1001`. Bitrate objetivo de video en bit/s, con prioridad sobre CRF si se indica explícitamente. |
| `--mute` / `--no-mute` | Elimina o conserva la primera pista de audio presente. MP4 usa AAC y WebM, Opus. Las portadas son imágenes fijas. |
| `--quality` | WebP 0–100 (mayor da más calidad), JPEG 2–31 (menor da más calidad), PNG 0–9 (nivel de compresión sin pérdida del códec), H.264 CRF 0–51 o VP9 CRF 0–63 (menor da más calidad). Al cambiar de formato en un perfil, revisá su valor. |
| `--drop-alpha` | Autoriza la pérdida de alfa para JPEG y video. Verificá visualmente el resultado si el recurso debe verse sobre un fondo concreto. |
| `--threads` | Hilos máximos solicitados al codificador, de 1 a 8. Predeterminado 2. La CLI procesa una variante a la vez. |

El inventario es recursivo y registra archivos ilegibles o ajenos a multimedia como errores. El JSON de inventario contiene `files` y `errors`. El de procesamiento contiene `transformations` y `errors`. Cada transformación incluye `source`, `output`, `settings`, `saved_bytes` y `saved_percent`. El porcentaje se calcula como (bytes originales − bytes finales) ÷ bytes originales × 100, redondeado a dos decimales. Un ahorro negativo indica que la salida creció. Los campos desconocidos o inaplicables se representan con `null`. El bitrate del contenedor incluye audio y sobrecarga cuando FFprobe puede estimarlo.

## Validación y alcance de la versión 1.0.0

- Las salidas se escriben temporalmente en el directorio de destino. Se verifica códec, dimensiones, audio, FPS solicitados y alfa cuando aplica, y se decodifica la salida completa antes de publicarla mediante un enlace duro sin sobrescritura. El destino requiere un sistema de archivos que admita enlaces duros en ese directorio. Si la operación falla, se informa el error y no se entrega una salida sin validar.
- El inventario describe la primera pista visual útil y la primera de audio. El video de salida conserva como máximo una pista de cada tipo. El alcance de imagen es fotografía o gráfica fija. El alfa de formatos indexados se inspecciona en el primer fotograma y el de otros formatos se informa según la pista detectada.
- La CLI genera video de 8 bits en `yuv420p`. La conversión HDR a SDR y la preservación de HDR quedan fuera del flujo, al igual que los másteres de edición y las salidas de audio independiente. La CLI rechaza WebP animado para procesamiento. Para entregas con varias pistas de audio, subtítulos o capítulos, usá un flujo audiovisual dedicado.
- MP4 usa H.264 con `yuv420p` y aplica `+faststart` para mover el índice al inicio. WebM usa VP9 con `yuv420p`. Ambos admiten `--mute` y `--no-mute`. Revisá visualmente color, encuadre y cuadros clave para elegir portada. Para recursos pesados, probá primero un fragmento y compará calidad y peso antes de convertir el resto.

[Manual de FFprobe](https://ffmpeg.org/ffprobe.html) · [Contenedores y faststart en FFmpeg](https://ffmpeg.org/ffmpeg-formats.html)
