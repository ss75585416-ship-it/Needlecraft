"""Shared command line, MCP and browser interface."""

import argparse, base64, io, json, zipfile
from pathlib import Path
from engine import generate


def job(data, opts):
    if not 0 < len(data) <= 15 * 1024 * 1024:
        raise ValueError("Image must be under 15 MB.")
    return generate(data, opts)


def files(r):
    q = r["report"]
    lines = ["sequence,rgb,stitches,sewn_path_mm"] + [
        f"{i},{v['hex']},{v['stitches']},{v['sewn_mm']}"
        for i, v in enumerate(q["thread_order"], 1)
    ]
    out = {
        "report.json": json.dumps(q, indent=2, ensure_ascii=False).encode(),
        "threads.csv": ("\r\n".join(lines) + "\r\n").encode(),
    }
    for key, name in [
        ("dst", "design.dst"),
        ("source", "mask.png"),
        ("preview", "preview.png"),
        ("flat", "paths.png"),
    ]:
        out[name] = base64.b64decode(r[key])
    return out


def save(r, folder):
    folder = Path(folder)
    out = files(r)
    folder.mkdir(parents=True, exist_ok=False)
    for name, data in out.items():
        (folder / name).write_bytes(data)
    return folder.resolve()


def archive(r):
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as out:
        for name, data in files(r).items():
            out.writestr(name, data)
    return z.getvalue()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Image to DST test job. All sizes in mm.")
    p.add_argument("image", type=Path)
    p.add_argument("--out", type=Path, required=True, help="New folder to create")
    for field, val in [
        ("width", 100),
        ("height", 100),
        ("hoop-width", 127),
        ("hoop-height", 127),
        ("margin", 5),
        ("density", 0.36),
        ("tolerance", 45),
    ]:
        p.add_argument("--" + field, type=float, default=val)
    p.add_argument("--colors", type=int, default=3)
    p.add_argument("--motion", choices=["auto", "run", "satin", "fill"], default="auto")
    p.add_argument(
        "--background", choices=["auto", "alpha", "black", "white"], default="auto"
    )
    p.add_argument("--fit", choices=["contain", "exact"], default="contain")
    p.add_argument("--petals", action="store_true")
    p.add_argument("--underlay", action="store_true")
    p.add_argument("--no-cleanup", action="store_false", dest="cleanup")
    a = vars(p.parse_args())
    out = a.pop("out")
    image = a.pop("image")
    try:
        if image.stat().st_size > 15 * 1024**2:
            raise ValueError("Maximum 15 MB.")
        r = job(image.read_bytes(), a)
        print(
            json.dumps(
                {"directory": str(save(r, out)), "report": r["report"]}, indent=2
            )
        )
    except (ValueError, OSError) as e:
        p.error(str(e))
