---
name: needlecraft
description: Convert a local raster motif to a test Tajima DST with the Needlecraft MCP tool and report review risks.
---

1. Confirm the input filename in the local inbox, maximum width and height, machine sewing field, material and intended placement. Convert inches with 25.4 mm per inch. Preserve proportions. For a blouse use measured usable space and motif size. Never silently shrink to fit.
2. Use convert_image with a plain filename, width_mm, height_mm, colors, hoop_width_mm, hoop_height_mm, pitch_mm, petals and motion. It reserves 5 mm per side. Start with auto and use petals only for touching flower lobes. For example use {"filename":"flower.png","width_mm":38.1,"height_mm":38.1,"colors":2,"petals":true,"motion":"auto","pitch_mm":0.36,"hoop_width_mm":127,"hoop_height_mm":127}.
3. Read the returned summary, flags and trial metrics. Check the cropped mask against the actual source and inspect the thread preview and path if your client can view local files. If you cannot view them, say so. Inspect spaces between curls, repeats, petal separation, eye details, edge spill and colour order. Report skipped regions, short stitches, repeated passes, dense needle points and travel.
4. Where a specific issue can be corrected, rerun with one changed setting at a time and compare actual outputs. Preserve user size. Stop if improvement stalls. Ask for a cleaner source or manual digitizing when needed. Never invent a quality rating.
5. Return the job location, DST and preview paths, size, count, colours, travel, warnings and limits. This is a digital test. Verify machine cuts and locks and sew a sample on matching scrap before production. Never send a job to a machine automatically.
