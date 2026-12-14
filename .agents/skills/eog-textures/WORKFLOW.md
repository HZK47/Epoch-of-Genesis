# Texture workflow reference

## Editable source and animation fixtures

For original work, save a compact JSON source with a character-to-RGBA `palette` and equal-length string `rows`, and edit individual characters at native resolution. For example `{"palette":{".":[0,0,0,0],"x":[255,180,64,255]},"rows":[".x","xx"]}`. Render with `python tools/agent/pixel_workflow.py render SOURCE.json OUTPUT.png`; generate nearest-neighbor review sheets with `python tools/agent/pixel_workflow.py preview SOURCE.json PREVIEW.png --scale 8 --repeat 3 --background dark` and repeat with `--background light`. Outputs refuse to overwrite existing files. Use `python tools/agent/pixel_workflow.py animation STRIP.png STRIP.png.mcmeta` to check frame dimensions, indices and durations. Inspect generated images visually and record any aesthetic review separately. Check local model texture paths and face UV shape with `python tools/agent/pixel_workflow.py model MODEL.json ASSETS_ROOT cdg`. Resolve any reported inherited or external references manually. These structural checks do not establish PNG decoder interoperability, correct visual UV mapping or in-game animation behavior; review those separately.


## Appearance selection and scope

Follow `STYLE_GUIDE.md` for the owner-directed optional EOG appearance and installed-vanilla fallback. Future coverage aims at every game item but remains unimplemented and unenumerated. Count vanilla IDs against the exact target version and derive modded/custom IDs from the final approved pack with `tools/agent/item_coverage.py`; retain source provenance and do not invent the final list. Never bundle Minecraft original textures as the fallback.

Create a multi-asset nearest-neighbor contact sheet in source order with `python tools/agent/pixel_workflow.py contact-sheet SOURCE1.json SOURCE2.json --output SHEET.png --scale 8 --columns 2 --background dark`. All inputs must use the same native dimensions. Repeat against a light background; inspect the sheet and its individual sprites manually.
