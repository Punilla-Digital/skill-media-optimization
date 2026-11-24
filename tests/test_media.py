import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-filter_threads", "1",
                    "-filter_complex_threads", "1", *args], check=True, capture_output=True)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class MediaTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        workspace = TemporaryDirectory(prefix=".media-test-", dir=ROOT)
        cls.addClassCleanup(workspace.cleanup)
        cls.base = Path(workspace.name)
        cls.originals = cls.base / "originals"
        cls.originals.mkdir()
        cls.image = cls.originals / "test.png"
        cls.video = cls.originals / "test.mp4"
        cls.alpha = cls.originals / "alpha.png"
        ffmpeg("-f", "lavfi", "-i", "testsrc2=size=320x180", "-frames:v", "1",
               "-compression_level", "0", "-threads", "1", str(cls.image))
        ffmpeg("-f", "lavfi", "-i", "testsrc2=size=320x180:rate=30",
               "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100",
               "-t", "2", "-c:v", "libx264", "-crf", "0", "-threads:v", "1",
               "-c:a", "aac", str(cls.video))
        ffmpeg("-f", "lavfi", "-i", "color=red@0.5:size=32x32,format=rgba",
               "-frames:v", "1", "-threads", "1", str(cls.alpha))
        cls.hashes = {path: digest(path) for path in cls.originals.iterdir()}

    def tearDown(self):
        self.assertEqual({path: digest(path) for path in self.originals.iterdir()}, self.hashes)

    def cli(self, *args, expected=0):
        result = subprocess.run(["python3", str(ROOT / "scripts/media.py"), *map(str, args), "--json"],
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_inventory_and_partial_errors(self):
        report = self.cli("inventory", self.originals, self.base / "missing", expected=1)
        self.assertEqual(len(report["files"]), 3)
        self.assertEqual(len(report["errors"]), 1)
        video = next(item for item in report["files"] if item["audio"])
        self.assertEqual((video["aspect_ratio"], video["fps"], video["codec"]), ("16:9", "30", "h264"))
        self.assertAlmostEqual(video["duration"], 2)
        self.assertGreater(video["bitrate"], 0)
        self.assertTrue(next(item for item in report["files"] if item["path"] == str(self.alpha))["alpha"])

    def test_image_compression_and_responsive(self):
        compressed_png = self.base / "compressed.png"
        self.assertGreater(self.cli("image", self.image, compressed_png)["transformations"][0]["saved_bytes"], 0)
        report = self.cli("image", self.image, self.base / "responsive.webp", "--profile", "gallery",
                          "--widths", 160, 320, 640)["transformations"]
        self.assertEqual([(r["output"]["width"], r["output"]["height"]) for r in report], [(160, 90), (320, 180)])
        for row in report:
            self.assertEqual(row["output"]["codec"], "webp")
            self.assertEqual(row["saved_bytes"], self.image.stat().st_size - Path(row["output"]["path"]).stat().st_size)
            self.assertGreater(row["saved_bytes"], 0)

    def test_responsive_partial_output(self):
        output = self.base / "partial.png"
        occupied = output.with_name("partial-80w.png")
        occupied.write_bytes(b"existing output")
        report = self.cli("image", self.image, output, "--widths", 80, 160, expected=1)
        self.assertEqual(len(report["errors"]), 1)
        self.assertEqual(len(report["transformations"]), 1)
        self.assertEqual(report["transformations"][0]["output"]["width"], 160)
        self.assertEqual(occupied.read_bytes(), b"existing output")

    def test_alpha_and_crop(self):
        output = self.base / "alpha.webp"
        row = self.cli("image", self.alpha, output, "--width", 16)["transformations"][0]
        self.assertTrue(row["output"]["alpha"])
        self.cli("image", self.alpha, self.base / "alpha.jpg", expected=1)
        self.cli("image", self.image, self.base / "crop.jpg", "--crop", 0, 0, 100, 100, expected=1)
        row = self.cli("image", self.image, self.base / "crop.jpg", "--crop", 0, 0, 100, 100,
                       "--approve-crop")["transformations"][0]
        self.assertEqual(row["output"]["width"], 100)

    def test_mp4_and_poster(self):
        output = self.base / "hero.mp4"
        row = self.cli("video", self.video, output, "--profile", "hero-desktop", "--width", 160,
                       "--fps", 15, "--start", 0.2, "--duration", 1)["transformations"][0]
        video = row["output"]
        self.assertEqual((video["width"], video["height"], video["fps"], video["audio"]), (160, 90, "15", False))
        self.assertAlmostEqual(video["duration"], 1, delta=0.07)
        self.assertGreater(row["saved_percent"], 0)
        self.assertEqual(row["saved_percent"], round(100 * (1 - video["bytes"] / row["source"]["bytes"]), 2))
        self.assertEqual(video["codec"], "h264")
        self.assertEqual((row["settings"]["profile"], row["settings"]["start"]), ("hero-desktop", 0.2))
        pixels = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                         "-show_entries", "stream=pix_fmt", "-of", "csv=p=0", str(output)],
                                        text=True)
        self.assertEqual(pixels.strip(), "yuv420p")
        data = output.read_bytes()
        self.assertLess(data.index(b"moov"), data.index(b"mdat"))
        before = digest(output)
        self.cli("video", self.video, output, expected=1)
        self.cli("video", self.video, self.video, expected=1)
        self.assertEqual(digest(output), before)
        poster = self.cli("poster", output, self.base / "poster.jpg", "--start", 0.4,
                          "--width", 80)["transformations"][0]["output"]
        self.assertEqual((poster["width"], poster["height"], poster["codec"]), (80, 45, "mjpeg"))

    def test_webm_and_audio(self):
        profiles = self.base / "custom-profiles.json"
        profiles.write_text(json.dumps({"test-mobile": {"mode": "video", "format": "mp4",
                                                        "width": 720, "height": 1280, "fps": 24,
                                                        "quality": 25, "mute": True, "pad": False,
                                                        "bitrate": 200000}}))
        row = self.cli("video", self.video, self.base / "padded.webm", "--profiles", profiles,
                       "--profile", "test-mobile", "--format", "webm", "--width", 120,
                       "--height", 160, "--pad", "--bitrate", 150000, "--fps", "24000/1001",
                       "--no-mute")["transformations"][0]
        result = row["output"]
        self.assertEqual((result["width"], result["height"], result["codec"], result["audio_codec"]),
                         (120, 160, "vp9", "opus"))
        self.assertEqual(result["fps"], "24000/1001")
        self.assertEqual(row["settings"]["bitrate"], 150000)
        mobile = self.cli("video", self.video, self.base / "mobile.mp4", "--profile", "hero-mobile",
                          "--quality", 29, "--no-mute", "--no-pad")["transformations"][0]
        self.assertEqual(mobile["settings"]["quality"], 29)
        self.assertEqual((mobile["output"]["codec"], mobile["output"]["audio_codec"],
                          mobile["output"]["fps"]), ("h264", "aac", "24"))


if __name__ == "__main__":
    unittest.main()
