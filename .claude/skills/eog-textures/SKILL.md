---
name: eog-textures
description: Create original Minecraft-style pixel-art item, block, ore, machine, GUI or entity textures and validate native PNG assets.
---

# eog-textures

Read `STYLE_GUIDE.md` in this skill directory for the later owner-provided distinct EOG ingot direction, the Minecraft compatibility reference, provenance restrictions and acceptance criteria. Find related existing assets, exact registry ID, resource path, model/UV layout, animation needs and intended material. Use original pixel-level designs at native dimensions. For simple items and blocks, create a starter with `python tools/agent/texture.py generate ingot copper .tmp/art/copper_ingot.png` or the ore/crystal/tile/machine variants. These are starting geometry, not final art or unique finished designs. Edit pixels, silhouette and palette intentionally for each item. Inspect with `python tools/agent/texture.py inspect .tmp/art/copper_ingot.png` and visually review at native size and nearest-neighbor 8x, including 3x3 tiling for tileable blocks. Never use blurred resampling, photorealism, random noise, pasted third-party art, text/watermarks, or texture-pack assets without explicit redistribution rights. Never launch a client to review. If an image model is available, use only with authorization and pixel-edit its draft to meet native-grid constraints; no external paid API dependency. Store original asset source, attribution/provenance, palette and review evidence. Structural validation is not visual approval; if unable to visually inspect, mark pending and do not claim quality. Do not generate actual game assets during bootstrap.


For native-grid JSON sources, animation and model checks, appearance coverage, and contact sheets, read [WORKFLOW.md](WORKFLOW.md) only when the task needs those details.
