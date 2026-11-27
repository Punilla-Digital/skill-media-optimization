# media-optimization 1.0.1

Skill y CLI local para inventariar y preparar imágenes y videos para web, aplicaciones, redes y producción audiovisual.

Requiere Python 3.9 o posterior, FFmpeg y FFprobe disponibles en `PATH`. Para todos los formatos hacen falta `libwebp`, `mjpeg`, `png`, `libx264`, `aac`, `libvpx-vp9` y `libopus` en la compilación de FFmpeg.

## Uso rápido

Ejecutá desde la raíz del repositorio. Creá la carpeta de salida antes de procesar. En Bash, `noclobber` también protege los informes contra redirecciones accidentales.

```bash
mkdir -p output
set -o noclobber
python3 scripts/media.py inventory originals --json > output/inventory.json
# Hero apaisado para escritorio, con un tramo de 8 segundos.
python3 scripts/media.py video originals/hero-horizontal.mov output/hero-desktop.mp4 \
  --profile hero-desktop --duration 8 --json > output/hero-desktop.json
# Hero móvil con una fuente vertical. --pad completa el lienzo si cambia la proporción.
python3 scripts/media.py video originals/hero-vertical.mov output/hero-mobile.mp4 \
  --profile hero-mobile --pad --duration 8 --json > output/hero-mobile.json
# Variantes responsive para cada foto seleccionada de la galería.
python3 scripts/media.py image originals/galeria.png output/galeria.webp \
  --profile gallery --widths 480 960 1440 --quality 78 --json > output/galeria.json
# Portada WebP a partir del fotograma del segundo 1, con ancho máximo de 960 px.
python3 scripts/media.py poster output/hero-desktop.mp4 output/hero-poster.webp \
  --start 1 --width 960 --quality 82 --json > output/hero-poster.json
```

Sin `--json`, la CLI muestra una línea por archivo o transformación. El código 1 indica que al menos una operación falló. Las operaciones exitosas quedan disponibles junto con los errores del mismo informe. Revisá las dimensiones efectivas de las variantes antes de escribir `srcset`.

- [Instrucciones de la skill](SKILL.md)
- [Parámetros y límites](references/technical.md)
- [Integración con Astro y producción audiovisual](references/integration.md)

## Perfiles predeterminados

| Perfil | Formato | Límite (px) | FPS | Calidad | Audio | Relleno |
| --- | --- | --- | --- | --- | --- | --- |
| `hero-desktop` | MP4 | 1920 × 1080 | 24 | CRF 24 | Silenciado | No |
| `hero-mobile` | MP4 | 720 × 1280 | 24 | CRF 25 | Silenciado | No |
| `hero-image` | WebP | Ancho 1920 | — | 82 | — | No |
| `gallery` | WebP | Ancho 1440 | — | 80 | — | No |
| `thumbnail` | WebP | 480 × 480 | — | 78 | — | No |
| `content-video` | MP4 | 1920 × 1080 | Sin conversión forzada | CRF 22 | Conserva la primera pista | No |
| `social-video` | MP4 | 1080 × 1920 | 30 | CRF 21 | Conserva la primera pista | Sí |
| `social-image` | JPEG | 1080 × 1350 | — | 3 | — | No |

Todos los perfiles de video usan CRF, sin bitrate objetivo predeterminado. Las salidas MP4 usan H.264, `yuv420p` y faststart. Para conservar el audio de un hero usá `--no-mute`. Para quitarlo de un video de contenido o redes usá `--mute`.

Podés ajustar el formato, las dimensiones, la calidad, los FPS y el bitrate de video desde la CLI, y alternar el audio y el relleno. Para quitar un límite de un perfil o desactivar un FPS predefinido, usá una copia de [profiles/defaults.json](profiles/defaults.json) con `--profiles` y eliminá la clave correspondiente. `mode` identifica el subcomando que admite el perfil. El códec, el formato de píxel y faststart forman parte del formato de entrega.

## Instalación manual

Desde la raíz del repositorio, ejecutá en Bash para instalar la versión etiquetada. La extracción conserva los archivos que ya existan.

```bash
mkdir -p "$HOME/.agents/skills/media-optimization" &&
  git archive v1.0.0 SKILL.md scripts profiles references |
  tar --keep-old-files -x -C "$HOME/.agents/skills/media-optimization"
```

## Validación

```bash
python3 -B -m unittest discover -s tests -v
python3 /ruta/a/skill-creator/scripts/quick_validate.py .
```

Las pruebas generan y limpian sus propios archivos sintéticos dentro del repositorio. El validador requiere el entorno de `skill-creator`.

## Instalación desde una revisión etiquetada

Desde el clon, verificá el commit con `git rev-parse v1.0.1^{commit}` y exportá la etiqueta en una carpeta nueva.

```bash
dest="$HOME/.agents/skills/media-optimization"
mkdir -p "$(dirname "$dest")" && mkdir "$dest" &&
  git archive v1.0.1 | tar -xf - -C "$dest"
```

Consultá el [changelog](CHANGELOG.md) para el historial de versiones.

Conservá los originales en su carpeta y escribí las variantes en otra. Para validar el flujo usá `python3 -B -m unittest discover -s tests -v`, que genera medios sintéticos y comprueba la preservación de los destinos.
