# Using Needlecraft with a small model

The repository supplies the code. A tool-enabled chat application on your computer launches the converter. The model picks options and explains the report. Needlecraft computes the needle movements. You can also run the converter entirely without a model.

## Set up once on Windows x64

1. On the repository page, choose **Code → Download ZIP**. Extract the whole folder somewhere writable. Keep it in that location.
2. Run **Start-Windows.bat**. It uses uv or 64-bit Python 3.11–3.13. Internet is needed to install dependencies. Check the flower with **Generate stitches**. Close the terminal when done.
3. Double-click **Setup-Assistant.bat**. This installs the optional MCP package and creates **needlecraft.local.json** with the correct paths for this computer, plus a sample image in **inbox**.
4. In an AI client supporting local MCP over stdio, add the server from that JSON. If you already have servers, merge only the **needlecraft** entry into **mcpServers**. If a form asks for command and arguments, copy the command and the single argument separately. Keep both paths absolute. Restart or reconnect the client, choose a model with tool calling, and confirm **convert_image** appears.
5. Try the prompt below. A successful test writes a new folder inside **jobs**. If the tool doesn't appear, check that your client supports starting local programs. Do not publish your generated JSON or private photos.

> Use the Needlecraft convert_image tool on flower.png. Set width_mm and height_mm to 38.1, hoop_width_mm and hoop_height_mm to 127, colors to 2, pitch_mm to 0.36, petals to true and motion to auto. Report the actual stitch dimensions, count, jumps, warnings and output folder. If you cannot run the tool, tell me.

## Use your own design

Copy your PNG, JPG, BMP or WebP to **inbox**. A file uploaded only to a remote chat is unavailable to this local tool. Include both maximum dimensions. For example, 4 inches is 101.6 mm. Use the actual sewing field specified by your machine.

> Convert mydesign.png from inbox with convert_image. Fit inside 101.6 × 90 mm on a 127 × 127 mm field. Use 3 colours and automatic movement. Report any lost details or travel warnings and tell me where to open preview.png and design.dst.

The tool returns local paths and a summary. View preview.png, paths.png, threads.csv and report.json from the new job directory. Compare the result with the source. A text-only model cannot inspect the preview. Check cuts and locks in your embroidery software and test on matching scrap.

## If your chat can only generate text

Ask it for a command using the options in the README. Review the command, then run it in PowerShell from the extracted folder after Windows setup. You can also use the browser studio directly.

~~~powershell
.\.venv\Scripts\python.exe convert.py example\flower.png --width 38.1 --height 38.1 --colors 2 --petals --out jobs\demo
~~~

For Linux or macOS follow the developer setup in the README, install the optional package with **.venv/bin/python -m pip install "mcp>=1.9,<2"**, then run **.venv/bin/python configure_assistant.py** and continue from step 4.
