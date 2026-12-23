# Needlecraft 0.3 | Image to Tajima DST

Local embroidery test jobs for flat-colour motifs. Python runs the image analysis, plan comparison, preview and DST export. A C++17 library handles row spacing, in-shape travel checks, fill subdivision and route ordering. The browser, command line and optional AI tool share one converter. No GPU, cloud account or AI key is required.

[Use a small LLM with Needlecraft](QUICKSTART.md) · [Assistant instructions](SKILL.md) · [MIT license](LICENSE)

## Start here on Windows 11

1. Right-click the ZIP, choose **Extract All**, and open the extracted folder containing **Start-Windows.bat** in a writable location.
2. Double-click **Start-Windows.bat**. Install uv or 64-bit Python 3.11, 3.12 or 3.13 first if you have neither. The launcher downloads Python dependencies on first use. Leave its window open.
3. The browser opens on your own computer. If it doesn't, copy the entire address starting with **http://127.0.0.1** from the terminal. Opening index.html directly won't start the converter.
4. Click **Generate stitches** with the built-in flower. Check **Thread**, **Path** and **Replay**. Enable **Jumps** to reveal unsewn travel in red. Compare stitch plans below the preview.
5. Choose **Full job ZIP** to keep the previews and settings together with the DST. **Download DST** saves only the machine file. Use Ctrl+C in the terminal to stop the studio after saving.

![Studio and flower example](example/studio.png)

The included flower is 1.5 × 1.5 inches with two colours. This build's test produced 1,373 stitches and 17 jump records grouped into 16 travel sequences. See **example/sample-job** for the saved output. Library versions and image decoding can change results slightly.

## Your first design

Choose or drop a PNG, JPG, WebP or BMP (up to 15 MiB and 25 megapixels). Use a tightly cropped motif with a transparent background or a single contrasting background colour. A photograph of a stitched blouse may include shadows, seams and fabric texture. Isolate the design first.

- **Size** is the maximum box. The app crops the background, centres the design and keeps proportions. Check the actual stitched width and height under the preview. Measure the garment and check the motif scale on paper before stitching. The default 5 × 5 inch field with 5 mm clearance per edge leaves 117 × 117 mm. Use the machine's actual sewing field.
- **Mask** shows the segmented artwork. If the flower centre disappears, lower background tolerance or use a transparent PNG with Transparent only. For a busy photo use fewer colours or simplify the artwork. Tiny components may be filtered even with cleanup off.
- **Automatic by shape** tests direction choices. Use **Separate touching petals** for flower-like regions and compare the result with it off. It can split other shapes incorrectly. **Centre-line run** traces a skeleton. **Satin where narrow** falls back to fill when a column is too wide. Broad fills have optional sparse underlay.
- **Pitch** is the target spacing in mm. A smaller number means more rows. Start at 0.36 for the demo, then check how it sews on your fabric. Regenerate from the artwork when changing size.
- **Check** holes, small leaves, colour boundaries and stitches across gaps. Zoom in and scrub the replay. If flagged for frequent travel, inspect jump locations and confirm machine settings for cutting and securing thread. For short stitches or missing details, isolate or enlarge the motif and compare again.

## What the job contains

| File | Purpose |
| --- | --- |
| design.dst | Test program with movement and colour-change records |
| threads.csv | Thread order, suggested RGB swatches, sewn counts and path length in mm. Match to available thread by eye. |
| mask.png | Cropped colour regions for checking the background removal |
| preview.png | Simulated thread on a dark surface |
| paths.png | Flat stitch path |
| report.json | Size, options, plan comparison, warnings, travel and object details |

The time estimate uses 700 stitches per minute plus 10 seconds per colour change. Actual cuts, hoop movement and stops take additional time. Sewn path length excludes locks, tails and fabric thickness. The simulation uses a 0.32 mm thread footprint. Coverage measures estimated overlap with the foreground mask across all colours. It cannot verify the appearance of individual colours or predict puckering.

**Test on scrap with matching fabric and stabilizer.** Verify scale, stitch order, thread cuts and tie-ins/offs in your machine software. This build does not insert explicit trims or locks. It does not calibrate pull compensation, place patterns on blouse pieces, automatically mirror repeats, reconstruct missing detail, or apply semantic peacock motions. It implements part of the proposed digitization workflow. A successful readback only verifies digital commands and counts.

## Command line

From the extracted folder after Windows setup, run in PowerShell. Choose a new output folder each time. Sizes are in millimetres.

~~~powershell
.\.venv\Scripts\python.exe convert.py example\flower.png --width 38.1 --height 38.1 --colors 2 --petals --out jobs\first-trial
.\.venv\Scripts\python.exe convert.py --help
~~~

Use --underlay for sparse support and --motion auto, run, satin or fill. The CLI option --fit exact stretches the source into the given box and can distort the shape. Keep the default contain for ordinary use. Jobs over 900 regions or 200,000 commands may be rejected.

## Connect an AI assistant (optional)

A small model can request a job through an MCP client that can start local stdio tools. A repository link alone cannot run a conversion. Start the studio once to install dependencies, then close it. For automatic setup, double-click **Setup-Assistant.bat** and follow the [quick start](QUICKSTART.md). To set up manually instead, run these PowerShell commands from the project folder.

~~~powershell
.\.venv\Scripts\python.exe -m ensurepip --upgrade
.\.venv\Scripts\python.exe -m pip install "mcp>=1.9,<2"
New-Item -ItemType Directory -Force inbox
Copy-Item example\flower.png inbox\
(Resolve-Path .).Path
~~~

In your client's MCP settings use the following example. Replace C:\\Needlecraft with the actual folder reported by the last command, keeping the doubled backslashes in JSON. Restart the client.

~~~json
{
  "mcpServers": {
    "needlecraft": {
      "command": "C:\\Needlecraft\\.venv\\Scripts\\python.exe",
      "args": ["C:\\Needlecraft\\assistant_tools.py"]
    }
  }
}
~~~

Try asking **Use convert_image on flower.png at 38.1 × 38.1 mm, two colours, petals true. Tell me the stitched size, warnings and preview path.**

Put your own image in **inbox** first. The tool accepts a plain filename and creates a separate **jobs** subfolder. It returns file paths and measurements to the client. The model needs separate image access to actually view a preview. The tool sends no image to an external service. Your chosen client may share its conversation and tool results. See SKILL.md for agent instructions.

## Developer setup and verification

On Linux or macOS with Python 3.11–3.13 and a C++17 compiler, run from this folder.

~~~sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python build_native.py
.venv/bin/python -m unittest discover -s tests -p test_engine.py -v
.venv/bin/python studio.py
~~~

A Windows x64 DLL and Linux x86-64 shared object are included. To rebuild the Windows DLL install ziglang==0.13.0 in the environment and run **python build_native.py --windows**. The optional test **python tests/test_mcp.py** requires the MCP package. If the launcher stops at setup, extract again in a fresh writable directory and check Python architecture and internet access. Avoid moving a created virtual environment.

**Design notes.** Image foreground is estimated from transparency or colour distance. Lab colour clusters are split into connected regions. Distance transforms estimate local width. The planner tests cross-grain, swept and horizontal candidates, with a single pass for run-only jobs. Thin shapes can use skeleton paths. Route choice uses reversible nearest endpoints and local improvements. The trial ranking considers geometry, defects and travel. Each candidate is encoded with pyembroidery, decoded again and checked against its movement records, header bounds, command counts and hoop. The displayed preview uses the decoded sequence.

## License

Released under the [MIT License](LICENSE). Third-party packages retain their own licenses. Keep your artwork, jobs and generated local configuration private.
