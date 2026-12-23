from pathlib import Path
from uuid import uuid4
from mcp.server.fastmcp import FastMCP
from convert import job, save

root = Path(__file__).resolve().parent
inbox = root / "inbox"
inbox.mkdir(exist_ok=True)
mcp = FastMCP("Needlecraft")


@mcp.tool()
def convert_image(
    filename: str,
    width_mm: float,
    height_mm: float,
    colors: int = 3,
    hoop_width_mm: float = 127,
    hoop_height_mm: float = 127,
    pitch_mm: float = 0.36,
    petals: bool = False,
    motion: str = "auto",
) -> dict:
    """Create a test DST from an image in inbox. Keep aspect ratio within box. Motion is auto, run, fill or satin. Inspect preview, flags and machine settings before test sewing."""
    p = inbox / filename
    if (
        p.name != filename
        or p.suffix.lower() not in {".jpg", ".png", ".jpeg", ".bmp", ".webp"}
        or p.resolve().parent != inbox.resolve()
        or p.is_symlink()
        or ":" in filename
    ):
        raise ValueError("Use a plain image filename from inbox.")
    if p.stat().st_size > 15 * 1024**2:
        raise ValueError("Maximum 15 MB.")
    result = job(
        p.read_bytes(),
        dict(
            width=width_mm,
            height=height_mm,
            colors=colors,
            hoop_width=hoop_width_mm,
            hoop_height=hoop_height_mm,
            density=pitch_mm,
            petals=petals,
            motion=motion,
        ),
    )
    folder = save(result, root / "jobs" / uuid4().hex)
    return dict(
        files=[str(path) for path in sorted(folder.iterdir())],
        summary={
            k: v
            for k, v in result["report"].items()
            if k not in ("objects", "skipped_ids")
        },
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
