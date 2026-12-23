import sys, subprocess
from pathlib import Path

win = sys.platform == "win32" or "--windows" in sys.argv
cmd = (
    [
        sys.executable,
        "-m",
        "ziglang",
        "c++",
        "-target",
        "x86_64-windows-gnu",
        "-fno-exceptions",
        "-fno-rtti",
        "-nostdlib++",
        "-s",
    ]
    if win
    else ["c++", "-fPIC"]
)
ext = "dll" if win else "dylib" if sys.platform == "darwin" else "so"
subprocess.run(
    cmd
    + ["-std=c++17", "-O3", "-shared", "native/core.cpp", "-o", "native/core." + ext],
    cwd=Path(__file__).resolve().parent,
    check=True,
)
