#!/usr/bin/env python3
"""Inventory and optimize local media with FFmpeg."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

IMAGE = {"webp": ("libwebp", "webp"), "jpeg": ("mjpeg", "mjpeg"), "png": ("png", "png")}
VIDEO = {"mp4": ("libx264", "h264"), "webm": ("libvpx-vp9", "vp9")}
EXT = {"jpeg": ".jpg", **{name: "." + name for name in ("webp", "png", "mp4", "webm")}}
PROFILE_FILE = Path(__file__).resolve().parents[1] / "profiles" / "defaults.json"


def run(*args):
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode:
        raise ValueError(result.stderr.strip() or f"{args[0]} terminó con código {result.returncode}")
    return result.stdout


def ratio(value):
    try:
        return Fraction(str(value).replace(":", "/")) or None
    except (ValueError, ZeroDivisionError):
        return None


def number(value, convert):
    return None if value in (None, "N/A") else convert(value)


def probe(path, alpha_formats):
    data = json.loads(run("ffprobe", "-v", "error", "-protocol_whitelist", "file", "-show_format", "-show_streams", "-of", "json", str(path)))
    container = data["format"]
    streams = data.get("streams", [])
    visual = next((s for s in streams if s["codec_type"] == "video"
                   and not s.get("disposition", {}).get("attached_pic")), None)
    audio = next((s for s in streams if s["codec_type"] == "audio"), None)
    stream = visual or audio or {}
    width, height = stream.get("width"), stream.get("height")
    sar = ratio(stream.get("sample_aspect_ratio")) or Fraction(1)
    rotation = next((int(s["rotation"]) for s in stream.get("side_data_list", [])
                     if "rotation" in s), 0) % 360
    if rotation in (90, 270):
        width, height, sar = height, width, 1 / sar
    formats = container.get("format_name", "").split(",")
    still = visual is not None and any(
        f.endswith("_pipe") or f in {"image2", "image2pipe"} for f in formats
    ) and stream.get("codec_name") != "apng"
    animated_webp = False
    if "webp_pipe" in formats:
        with path.open("rb") as handle:
            header = handle.read(21)
        animated_webp = len(header) == 21 and header[12:16] == b"VP8X" and bool(header[20] & 2)
        still = still and not animated_webp
    fps = None if still else ratio(stream.get("avg_frame_rate"))
    alpha = None
    if visual:
        pixel_format = stream.get("pix_fmt")
        alpha = pixel_format in alpha_formats if pixel_format and pixel_format != "pal8" else None
        if stream.get("tags", {}).get("alpha_mode") == "1":
            alpha = True
        if pixel_format == "pal8":
            # Inspect the decoded palette for transparency used by the first frame.
            frame = subprocess.run(
                ["ffmpeg", "-v", "error", "-threads", "1", "-protocol_whitelist", "file", "-i", str(path),
                 "-map", f"0:{stream['index']}", "-frames:v", "1", "-filter_threads", "1",
                 "-pix_fmt", "rgba", "-c:v", "rawvideo", "-threads", "1", "-f", "rawvideo", "pipe:1"],
                capture_output=True, check=False,
            )
            if frame.returncode == 0 and frame.stdout:
                alpha = any(value != 255 for value in frame.stdout[3::4])
    if animated_webp and header[20] & 16:
        alpha = True
    return {
        "path": str(path), "format": container.get("format_name"),
        "bytes": path.stat().st_size, "width": width, "height": height,
        "aspect_ratio": str(Fraction(width, height) * sar).replace("/", ":") if width and height else None,
        "sar": str(sar) if visual else None, "rotation": rotation,
        "duration": None if still else number(container.get("duration") or stream.get("duration"), float),
        "fps": str(fps) if visual and fps else None,
        "codec": stream.get("codec_name"), "bitrate": None if still else number(container.get("bit_rate"), int),
        "video_bitrate": None if still else number(stream.get("bit_rate"), int) if visual else None,
        "audio": audio is not None, "audio_codec": audio.get("codec_name") if audio else None,
        "alpha": alpha, "still": still, "animated_webp": animated_webp, "video_index": visual["index"] if visual else None,
        "audio_index": audio["index"] if audio else None,
    }


def inventory(inputs, alpha_formats):
    records, errors = [], []
    for item in inputs:
        paths = [item]
        if item.is_dir() and not item.is_symlink():
            paths = sorted(p for p in item.rglob("*") if p.is_file() and not p.is_symlink())
        for path in paths:
            try:
                if not path.is_file():
                    raise ValueError("se necesita un archivo regular")
                record = probe(path.absolute(), alpha_formats)
                if not record["codec"]:
                    raise ValueError("sin pistas de imagen, video o audio")
                records.append(record)
            except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
                errors.append({"path": str(path), "error": str(exc)})
    return {"files": records, "errors": errors}


def geometry(source, options, video):
    width, height = source["width"], source["height"]
    sar = Fraction(source["sar"])
    filters = []
    if options.crop:
        x, y, cropped_width, cropped_height = options.crop
        if not options.approve_crop:
            raise ValueError("se requiere --approve-crop para aplicar el encuadre")
        if x + cropped_width > width or y + cropped_height > height:
            raise ValueError("el recorte excede el fotograma")
        filters.append(f"crop={cropped_width}:{cropped_height}:{x}:{y}:exact=1")
        width, height = cropped_width, cropped_height
    display_width = width * sar
    scale = min(Fraction(1), Fraction(options.width, display_width) if options.width else 1,
                Fraction(options.height, height) if options.height else 1)
    if options.pad and not (options.width and options.height):
        raise ValueError("--pad requiere ancho y alto")
    step = 2 if video else 1
    out_width = int(display_width * scale) // step * step
    out_height = int(height * scale) // step * step
    if min(out_width, out_height) < step:
        raise ValueError("resolución resultante demasiado pequeña")
    if (out_width, out_height) != (width, height):
        filters.append(f"scale={out_width}:{out_height}:flags=lanczos")
    filters.append("setsar=1")
    if options.pad:
        out_width, out_height = options.width, options.height
        if out_width % step or out_height % step:
            raise ValueError("el lienzo de video requiere dimensiones pares")
        if not video and source["alpha"] is not False and options.format != "jpeg":
            filters.append("format=rgba")
        color = "black@0" if not video and source["alpha"] is not False and options.format != "jpeg" else "black"
        filters.append(f"pad={out_width}:{out_height}:(ow-iw)/2:(oh-ih)/2:color={color}")
    return filters, (out_width, out_height)


def encode(source, output, mode, options, alpha_formats):
    video = mode == "video"
    if source["animated_webp"]:
        raise ValueError("WebP animado fuera del alcance de esta CLI")
    if source["video_index"] is None or (mode == "image" and not source["still"]):
        raise ValueError("la operación requiere una imagen fija" if mode == "image" else "falta una pista visual")
    if mode in {"video", "poster"} and source["still"]:
        raise ValueError("la operación requiere video como entrada")
    if source["rotation"] % 90:
        raise ValueError("rotación de origen no ortogonal")
    if source["alpha"] is not False and (video or options.format == "jpeg") and not options.drop_alpha:
        raise ValueError("el formato de salida puede perder transparencia, confirmá con --drop-alpha")
    if (options.start is not None and source["duration"] is not None
            and options.start >= source["duration"]):
        raise ValueError("el inicio supera la duración de origen")
    filters, dimensions = geometry(source, options, video)
    encoder, codec = (VIDEO if video else IMAGE)[options.format]
    args = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-filter_threads", "1",
            "-threads", "1", "-protocol_whitelist", "file", "-i", source["path"], "-map", f"0:{source['video_index']}",
            "-map_metadata", "-1", "-map_chapters", "-1", "-c:v", encoder, "-threads:v", str(options.threads)]
    if options.start is not None:
        args += ["-ss", str(options.start)]
    if options.duration is not None:
        args += ["-t", str(options.duration)]
    if options.fps:
        filters.append(f"fps={options.fps}")
    args += ["-vf", ",".join(filters)]
    with_audio = video and source["audio"] and not options.mute
    if with_audio:
        args += ["-map", f"0:{source['audio_index']}", "-c:a",
                 "aac" if options.format == "mp4" else "libopus", "-b:a", "128k", "-threads:a", "1"]
    else:
        args += ["-an"]
    if video:
        args += ["-pix_fmt", "yuv420p"]
        args += ["-b:v", str(options.bitrate)] if options.bitrate else ["-crf", str(options.quality)]
        if options.format == "mp4":
            args += ["-preset", "medium", "-movflags", "+faststart"]
        else:
            args += ["-deadline", "good", "-cpu-used", "3"]
            if not options.bitrate:
                args += ["-b:v", "0"]
    else:
        args += ["-frames:v", "1", "-f", "image2", "-update", "1"]
        if options.format == "webp":
            args += ["-quality", str(options.quality)]
        elif options.format == "jpeg":
            args += ["-q:v", str(options.quality)]
        else:
            args += ["-compression_level", str(options.quality)]
    with TemporaryDirectory(prefix=".media-", dir=output.parent) as temporary:
        candidate = Path(temporary) / output.name
        run(*args, "-n", str(candidate))
        final = probe(candidate, alpha_formats)
        if (final["codec"] != codec or (final["width"], final["height"]) != dimensions
                or final["audio"] != with_audio or not final["bytes"]):
            raise ValueError("la salida no coincide con el códec, las dimensiones o el audio esperados")
        if options.fps and ratio(final["fps"]) != options.fps:
            raise ValueError("la salida no coincide con los FPS solicitados")
        if not video and options.format != "jpeg" and source["alpha"] is True and final["alpha"] is not True:
            raise ValueError("no se pudo verificar el canal alfa en la salida")
        run("ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "1", "-protocol_whitelist", "file", "-i", str(candidate),
            "-map", "0:v:0", "-map", "0:a:0?", "-f", "null", "-")
        output.hardlink_to(candidate)
    final["path"] = str(output)
    return final


def positive(value):
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("se requiere un entero positivo")
    return parsed


def seconds(value):
    parsed = ratio(value)
    if parsed is None and value not in {"0", "0.0"}:
        raise argparse.ArgumentTypeError("se requieren segundos válidos")
    if parsed is not None and parsed < 0:
        raise argparse.ArgumentTypeError("se requieren segundos no negativos")
    return float(parsed or 0)


def parser():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="mode", required=True)
    inventory_cmd = commands.add_parser("inventory")
    inventory_cmd.add_argument("inputs", type=Path, nargs="+")
    for mode in ("image", "video", "poster"):
        command = commands.add_parser(mode)
        command.add_argument("input", type=Path)
        command.add_argument("output", type=Path)
        command.add_argument("--format", choices=VIDEO if mode == "video" else IMAGE)
        command.add_argument("--profile")
        command.add_argument("--profiles", type=Path, default=PROFILE_FILE)
        command.add_argument("--width", type=positive)
        command.add_argument("--height", type=positive)
        command.add_argument("--quality", type=int)
        command.add_argument("--crop", nargs=4, type=int, metavar=("X", "Y", "W", "H"))
        command.add_argument("--approve-crop", action="store_true")
        command.add_argument("--pad", action=argparse.BooleanOptionalAction)
        command.add_argument("--drop-alpha", action="store_true")
        command.add_argument("--threads", type=positive, default=2)
        if mode == "image":
            command.add_argument("--widths", type=positive, nargs="+")
        if mode != "image":
            command.add_argument("--start", type=seconds)
        if mode == "video":
            command.add_argument("--duration", type=seconds)
            command.add_argument("--fps")
            command.add_argument("--bitrate", type=positive)
            command.add_argument("--mute", action=argparse.BooleanOptionalAction)
    for command in commands.choices.values():
        command.add_argument("--json", action="store_true", help="emitir JSON por stdout")
    return cli


def configure(options):
    video = options.mode == "video"
    settings = {"width": None, "height": None, "quality": None, "pad": False}
    if video:
        settings.update(fps=None, bitrate=None, mute=False)
    options.duration = getattr(options, "duration", None)
    options.start = getattr(options, "start", None)
    if not video:
        options.fps = None
    options.widths = getattr(options, "widths", None)
    if options.profile:
        profile = json.loads(options.profiles.read_text())[options.profile]
        if profile.get("mode") != ("video" if video else "image"):
            raise ValueError("el perfil no corresponde a la operación")
        unknown = set(profile) - settings.keys() - {"mode", "format"}
        if unknown:
            raise ValueError(f"opciones de perfil desconocidas: {sorted(unknown)}")
        settings.update({name: value for name, value in profile.items() if name != "mode"})
    if options.widths:
        settings["width"] = None
    if video and options.quality is not None:
        settings["bitrate"] = None
    settings.setdefault("format", None)
    for name, value in settings.items():
        if getattr(options, name) is None:
            setattr(options, name, value)
    suffix = options.output.suffix.lower()
    options.format = options.format or ("jpeg" if suffix in {".jpg", ".jpeg"} else suffix.lstrip("."))
    if options.format not in (VIDEO if video else IMAGE):
        raise ValueError("formato de salida inválido")
    if suffix != EXT[options.format] and not (suffix == ".jpeg" and options.format == "jpeg"):
        raise ValueError("la extensión debe coincidir con el formato")
    defaults = {"jpeg": (3, 2, 31), "png": (6, 0, 9), "webp": (80, 0, 100),
                "mp4": (23, 0, 51), "webm": (32, 0, 63)}
    default, low, high = defaults[options.format]
    options.quality = default if options.quality is None else options.quality
    if type(options.quality) is not int or not low <= options.quality <= high:
        raise ValueError(f"calidad fuera del rango {low}–{high}")
    for name in ("width", "height", "bitrate"):
        value = getattr(options, name, None)
        if value is not None and (type(value) is not int or value <= 0):
            raise ValueError(f"{name} debe ser un entero positivo")
    if any(type(getattr(options, name)) is not bool for name in (("pad", "mute") if video else ("pad",))):
        raise ValueError("pad y mute deben ser booleanos")
    if options.fps is not None:
        options.fps = ratio(options.fps)
        if options.fps is None or options.fps <= 0:
            raise ValueError("FPS inválidos")
    if options.duration == 0:
        raise ValueError("la duración debe ser mayor que cero")
    if options.crop:
        x, y, width, height = options.crop
        if min(x, y) < 0 or min(width, height) <= 0:
            raise ValueError("recorte inválido")
    if options.widths and (options.pad or options.width is not None):
        raise ValueError("--widths no se combina con ancho fijo ni relleno")
    if not 1 <= options.threads <= 8:
        raise ValueError("--threads admite de 1 a 8")


def process(options, alpha_formats):
    configure(options)
    if not options.input.is_file():
        raise ValueError("se necesita un archivo regular de entrada")
    source = probe(options.input.absolute(), alpha_formats)
    output = options.output.absolute()
    records, errors, dimensions_seen = [], [], set()
    for width in sorted(set(options.widths)) if options.widths else [None]:
        result_path = (output.with_name(f"{output.stem}-{width}w{output.suffix}") if width else output)
        if width:
            options.width = width
        try:
            if result_path.exists() or result_path.is_symlink():
                raise ValueError("la salida ya existe")
            if width and source["video_index"] is not None:
                _, dimensions = geometry(source, options, False)
                if dimensions in dimensions_seen:
                    continue
            final = encode(source, result_path, options.mode, options, alpha_formats)
            dimensions_seen.add((final["width"], final["height"]))
            saved = source["bytes"] - final["bytes"]
            recorded_options = {key: str(value) if isinstance(value, Fraction) else value
                                for key, value in vars(options).items()
                                if key not in {"json", "input", "output", "profiles", "widths"}}
            records.append({"source": source, "output": final, "saved_bytes": saved,
                            "saved_percent": round(saved * 100 / source["bytes"], 2),
                            "settings": recorded_options})
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            errors.append({"path": str(result_path), "error": str(exc)})
    return {"transformations": records, "errors": errors}


def show(report):
    for record in report.get("files", []):
        print(f"{record['path']} | {record['bytes']} B | {record['format']} | "
              f"{record['width']}×{record['height']} | DAR {record['aspect_ratio']} | "
              f"{record['duration']} s | {record['fps']} FPS | {record['codec']} | "
              f"{record['bitrate']} bit/s | audio {record['audio']} | alfa {record['alpha']}")
    for record in report.get("transformations", []):
        print(f"{record['output']['path']} | {record['source']['bytes']} → "
              f"{record['output']['bytes']} B | ahorro {record['saved_percent']} %")
    for error in report["errors"]:
        print(f"{error['path']}: {error['error']}", file=sys.stderr)


def main():
    options = parser().parse_args()
    key = "files" if options.mode == "inventory" else "transformations"
    try:
        formats = json.loads(run("ffprobe", "-v", "error", "-show_pixel_formats", "-of", "json"))
        alpha_formats = {f["name"] for f in formats["pixel_formats"] if f["flags"]["alpha"]}
        report = (inventory(options.inputs, alpha_formats) if options.mode == "inventory"
                  else process(options, alpha_formats))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
        report = {key: [], "errors": [{"path": getattr(options, "input", "ffprobe"), "error": str(exc)}]}
    if options.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    else:
        show(report)
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
