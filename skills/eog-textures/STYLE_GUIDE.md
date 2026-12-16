# Minecraft-style texture guide

## Direction and references

Make textures look at home beside the original Minecraft Java textures: match the appropriate vanilla reference's pixel scale, silhouettes, material treatment, palette, contrast, edge detail and shading. Minecraft-like consistency is the goal across vanilla, modded and custom assets; do not impose a separate EOG-specific style or the earlier ingot examples. Compare with the nearest relevant texture and its neighbors, adapting the design to the actual object.

The owner-selected [minecraft-textures repository](https://github.com/ItsBrian/minecraft-textures) is a visual reference. Its assets are from Java 1.19; check the actual target version and model or UV layout rather than assuming it specifies 1.21.1. Create original pixels or use assets with verified permission. A public repository or this project's MIT code license does not grant redistribution rights to Minecraft or third-party art. Keep source, authorship and license provenance.

## Pixel scale and materials

- Use the reference and asset layout as the authority. Item sprites and ordinary block faces are generally 16x16; use a different size where the relevant asset, UV layout, animation or approved pack resolution requires it. Preserve hard pixel edges; enlarge previews with nearest-neighbor scaling, not smoothing.
- Use readable silhouettes, Minecraft-like clusters and purposeful detail. Match the material's reference colors and shading: stone should read as stone, wood as wood, metal as metal, and so on. Avoid photorealistic rendering, blur, gradients made from smooth resampling, and random noise. Use as many shades as the reference and subject need instead of imposing a fixed palette or light direction.
- Preserve transparency, tinting and render-layer behavior appropriate to the actual reference. Use transparent background pixels for item sprites; do not paint a preview checkerboard into an asset. Use partial alpha when the intended vanilla-like effect needs it.

## Asset types

- **Blocks:** Match the relevant vanilla material, face layout and texture orientation. Check top, side, bottom, overlays and directional variants separately where applicable. Verify seamless repetition for tileable faces and inspect connected edges.
- **Items:** Match vanilla item sprite scale, outline, perspective, highlight and material detail. Preserve readable shapes at native size; check item models, layers and tinting where applicable.
- **Fluids and animated effects:** Identify the actual still, flowing, overlay or other textures used by the target implementation. Match the reference's transparency, color and pixel motion. Follow the target texture's frame layout and `.mcmeta` rules; inspect every frame and seam. Do not assume all fluids share the same files, dimensions or tint behavior.
- **Entities, armor, particles, effects, GUI and other assets:** Use the target's actual UV layout, sprite or atlas coordinates, dimensions, transparency and animation. Match comparable vanilla textures at their intended scale; a square 16x16 image is not automatically correct for a sheet or interface.

## Workflow and checks

1. Identify the target registry/resource ID, Minecraft version, namespace, relevant vanilla visual reference, texture and model/UV layout, variants, tint and animation requirements. Use the installed target assets as references where permitted; do not assume the older example repository is version-correct.
2. Draw and edit native-grid pixels. The project starter generators may be used as rough drafts, never as automatic approval. For editable JSON pixel sources use `tools/agent/pixel_workflow.py render`; use `preview` for nearest-neighbor dark/light previews and 3x3 tiling where relevant, and `contact-sheet` for comparing related sprites. Outputs do not overwrite existing files.
3. Inspect at native size and enlarged on light and dark backgrounds. Compare with relevant vanilla neighbors, check tiling and variants, and review animations frame by frame. Record visual review or leave it pending.
4. Check the PNG path, actual dimensions and alpha; use `tools/agent/texture.py inspect` for supported square PNGs. Use `tools/agent/pixel_workflow.py animation` for supported animation metadata and `model` for local texture paths and UV structure. Resolve inherited/external references and validate target-version resource loading separately. A structural check is not visual or in-game approval; do not launch Minecraft during bootstrap.
5. Keep selectable resource-pack overrides under that pack's `assets/<namespace>/` paths. With overrides disabled, use installed vanilla or mod resources as applicable; do not bundle Minecraft's original assets as a fallback. Verify resource-pack priority, models, tints and animation in an authorized future test.

## Coverage

The long-term request includes every game item, and the same guide applies to requested block, fluid and other asset textures. Derive item IDs from a provenance-recorded registry for the exact target and final approved pack; do not invent a final mod list or treat missing registry data as complete coverage. `tools/agent/item_coverage.py` tracks supplied item IDs, texture paths and review evidence; it does not establish full registry completeness, actual model resolution, art quality or in-game behavior.
