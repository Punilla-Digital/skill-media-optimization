---
name: media-optimization
description: Inventariar y optimizar imágenes y videos locales con FFmpeg y FFprobe para sitios estáticos, aplicaciones, redes sociales y entregas audiovisuales. Usar para estimar tamaños, crear variantes, comprimir, encuadrar o generar portadas a partir de material ya disponible.
metadata:
  version: "1.0.1"
---

# Media Optimization

1. Ejecutá `python3 scripts/media.py inventory ORIGEN --json` desde la carpeta de la skill. Revisá errores parciales y detectá resolución, relación de aspecto, FPS, audio, alfa y peso antes de elegir conversiones.
2. Identificá el destino, encuadre, tamaño de visualización y necesidad de audio. Elegí un perfil de [profiles/defaults.json](profiles/defaults.json) o parámetros explícitos. Priorizá resolución útil y duración antes de sacrificar calidad.
3. Procesá únicamente los archivos seleccionados con `image`, `video` o `poster`. Conservá los originales y usá destinos nuevos. Preferí ajuste proporcional o relleno. Usá `--approve-crop` solo con un encuadre autorizado. Revisá la necesidad de alfa antes de elegir JPEG o video.
4. Revisá visualmente encuadre, artefactos y color, y confirmá el audio cuando corresponda. La CLI sondea y decodifica la salida antes de entregarla. Registrá origen, salida, parámetros, errores y diferencia de peso con `--json`.
5. Entregá los archivos validados junto con el registro. Para un sitio estático, incorporá las variantes ya generadas como recursos de publicación.

Trabajá con material local seleccionado por el usuario. Preservá los originales, evitá sobrescrituras y procesá en serie con pocos hilos. Usá el Python, FFmpeg y FFprobe disponibles. Pedí autorización antes de instalar herramientas. Las descargas y las integraciones con redes sociales quedan fuera del flujo.

- Consultá [la referencia técnica](references/technical.md) para parámetros, validación y límites.
- Consultá [la guía de integración](references/integration.md) para Astro, otras skills y entregas audiovisuales.
