import unittest, io, math, base64, zipfile
from pathlib import Path
from PIL import Image, ImageDraw
import pyembroidery as pe
from engine import decode_dst, write_dst
from convert import archive, job

sample = Path(__file__).resolve().parents[1] / "example" / "flower.png"


def png(i):
    b = io.BytesIO()
    i.save(b, "PNG")
    return b.getvalue()


class Conversion(unittest.TestCase):
    def test_codec(self):
        records = [("s", x, y) for x in range(-121, 122) for y in range(-121, 122)]
        records[::2] = records[::2][::-1]
        self.assertEqual(decode_dst(write_dst(records)), records)

    def test_roundtrip(self):
        for opts in [
            dict(petals=True),
            dict(underlay=True),
            dict(motion="run"),
            dict(motion="satin"),
            dict(motion="fill"),
        ]:
            with self.subTest(opts=opts):
                r = job(
                    sample.read_bytes(), dict(width=38.1, height=38.1, colors=2, **opts)
                )
                q = r["report"]
                raw = base64.b64decode(r["dst"])
                read = pe.read_dst(
                    io.BytesIO(raw), settings={"trim_at": 999999, "clipping": False}
                )
                self.assertEqual(len(r["sequence"]) + 1, len(read.stitches))
                for (k, x, y, c), (a, b, f) in zip(r["sequence"], read.stitches):
                    self.assertEqual((x, y), (a / 10, b / 10))
                    self.assertEqual(
                        f, {"s": pe.STITCH, "j": pe.JUMP, "c": pe.COLOR_CHANGE}[k]
                    )
                self.assertEqual(
                    sum(q["stitches_by_type"].values()), q["sewn_stitches"]
                )
                if opts.get("underlay"):
                    self.assertIn("underlay", q["stitches_by_type"])
                self.assertEqual(q["color_changes"], 1)
                self.assertLessEqual(q["max_stitch_mm"], 6.6)
                self.assertGreater(q["min_stitch_mm"], 0)
                for field in ["width_mm", "height_mm"]:
                    self.assertLessEqual(q[field], 38.1)
                self.assertEqual(
                    len(zipfile.ZipFile(io.BytesIO(archive(r))).namelist()), 6
                )
                self.assertEqual(read.stitches[-1][2], pe.END)

    def test_invalid(self):
        for opts in [
            dict(width=-1),
            dict(colors=0),
            dict(hoop_width=40),
            dict(density=0.2),
            dict(motion="bad"),
        ]:
            with self.assertRaises(ValueError):
                job(sample.read_bytes(), opts)
        with self.assertRaises(ValueError):
            job(png(Image.new("RGB", (100, 100), "white")), {})
        with self.assertRaises(ValueError):
            decode_dst(b"bad")

    def test_ring_opening(self):
        im = Image.new("L", (151, 151), 255)
        d = ImageDraw.Draw(im)
        d.ellipse((10, 10, 140, 140), 0)
        d.ellipse((50, 50, 100, 100), 255)
        r = job(png(im), dict(width=50, height=50, colors=1))
        x = y = 0
        for kind, a, b, c in r["sequence"]:
            if kind == "s":
                for i in range(11):
                    self.assertGreater(
                        math.hypot(x + (a - x) * i / 10, y + (b - y) * i / 10), 8.8
                    )
            x, y = a, b

    def test_two_islands(self):
        im = Image.new("RGBA", (120, 60))
        d = ImageDraw.Draw(im)
        for x in (10, 90):
            d.rectangle((x, 10, x + 20, 45), fill=(235, 180, 50, 255))
        r = job(png(im), dict(width=85, height=40, colors=1))
        self.assertAlmostEqual(r["report"]["width_mm"], 85, delta=0.25)
        for k, x, y, c in r["sequence"]:
            if k == "s":
                self.assertGreater(abs(x), 24)
        self.assertGreater(r["report"]["jump_distance_mm"], 45)
