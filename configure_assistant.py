"""Generate a local stdio configuration without changing any AI client's settings."""

import json
import sys
from pathlib import Path


def main():
    import mcp.server.fastmcp
    import engine

    root = Path(__file__).resolve().parent
    inbox = root / "inbox"
    inbox.mkdir(exist_ok=True)
    if inbox.is_symlink() or inbox.resolve().parent != root:
        raise SystemExit("Use a real inbox folder inside the project.")
    sample = inbox / "flower.png"
    if not sample.is_symlink() and not sample.exists():
        with sample.open("xb") as f:
            f.write((root / "example" / "flower.png").read_bytes())
    config = {
        "mcpServers": {
            "needlecraft": {
                "command": sys.executable,
                "args": [str(root / "assistant_tools.py")],
            }
        }
    }
    data = json.dumps(config, indent=2, ensure_ascii=False)
    out = root / "needlecraft.local.json"
    if out.is_symlink():
        raise SystemExit("Please remove the link at the configuration path.")
    out.write_text(data + "\n", encoding="utf-8")
    print("Copy the Needlecraft server entry into your local MCP client settings.")
    print(out)
    print(data)
    print("Image folder", inbox)
    print("After reconnecting, ask your assistant to use convert_image on flower.png.")


if __name__ == "__main__":
    main()
