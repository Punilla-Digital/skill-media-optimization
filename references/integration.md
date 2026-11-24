# Integración

- **project-bootstrap**. Cuando esté disponible, usalo para acordar la estructura y las rutas del proyecto. Mantené originales, derivados y registros en las ubicaciones acordadas. Pasá a esta skill el inventario o las rutas locales y el destino de cada archivo.
- **web-development**. Tomá del diseño las dimensiones visibles, los puntos de quiebre y la intención del encuadre. Entregá variantes con sus dimensiones reales, peso y portada. Si el diseño usa `object-fit: cover`, revisá también el encuadre que aplica el navegador.
- **node-environment**. Usalo si la tarea requiere reproducir o compilar un proyecto Astro con Node y NVM. Ejecutá la optimización local antes de la compilación. La CLI funciona independientemente de Node.
- **Astro**. Copiá los derivados preparados a `public/media/` para que se sirvan o se copien en la compilación tal como están. Con la base por defecto, referencialos desde `/media/`. Si el proyecto tiene una base personalizada, incluí ese prefijo. Usá `srcset` y `sizes` con los anchos medidos, o `<picture>` cuando cambie la composición por dispositivo. Para video, enlazá la portada y las fuentes MP4/WebM con su MIME correspondiente. El alojamiento estático recibe los archivos finales. [Imágenes en Astro](https://docs.astro.build/en/guides/images/)
- **Producción audiovisual**. Acordá destino, relación de aspecto, FPS, rango de tiempo y audio por entrega. Conservá las fuentes de edición y tratá las exportaciones de la skill como derivados de revisión o distribución. Guardá el JSON junto con los entregables para repetir una conversión o comparar versiones.

## Originales de Windows desde WSL

1. Conservá los originales en Windows. En Bash, accedé a ellos con rutas entre comillas, por ejemplo `/mnt/c/Users/Usuario/Videos/Entrega/clip.mov`.
2. Usá un directorio de trabajo de Linux bajo `$HOME`. Para muchos archivos o lecturas repetidas, copiá allí solo los originales seleccionados y trabajá sobre esas copias. Para un archivo puntual, podés leerlo directamente desde `/mnt/c`.
3. Generá las salidas y los JSON en el sistema de archivos de Linux. Validá allí los resultados antes de copiar los derivados que necesites de vuelta a Windows. Esto evita depender del soporte de enlaces duros del montaje de destino.

Desde el repositorio ubicado en el sistema de archivos de Linux:

```bash
mkdir -p output
set -o noclobber
python3 scripts/media.py video '/mnt/c/Users/Usuario/Videos/Entrega/clip.mov' \
  output/hero.mp4 --profile hero-desktop --json > output/hero.json
```

[Microsoft Learn sobre sistemas de archivos en WSL](https://learn.microsoft.com/en-us/windows/wsl/interop)
