import sys, asyncio
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import shutil, tempfile


async def verify():
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        for f in root.glob("*.py"):
            shutil.copy(f, t)
        shutil.copytree(root / "native", t / "native")
        (t / "inbox").mkdir()
        shutil.copy(root / "example/flower.png", t / "inbox")
        async with stdio_client(
            StdioServerParameters(
                command=sys.executable, args=[str(t / "assistant_tools.py")]
            )
        ) as (rd, wr):
            async with ClientSession(rd, wr) as session:
                await session.initialize()
                assert (await session.list_tools()).tools[0].name == "convert_image"
                for filename, error in [("flower.png", False), ("../flower.png", True)]:
                    res = await session.call_tool(
                        "convert_image",
                        dict(
                            filename=filename, width_mm=38.1, height_mm=38.1, colors=2
                        ),
                    )
                    assert error == res.isError, res.content
                assert len(list(t.glob("jobs/*/design.dst"))) == 1
                print("MCP conversion and path rejection passed")


if __name__ == "__main__":
    asyncio.run(verify())
