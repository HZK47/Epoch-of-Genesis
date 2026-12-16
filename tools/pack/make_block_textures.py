"""Generates original 16x16 block textures for the cdg travel blocks (AD-019 follow-up).

Standard library only; reuses the PNG encoder from make_item_textures. Pixels are original.
Faces: a framed panel filled with deterministic two-tone speckle and a centre motif.
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from make_item_textures import png_bytes  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
TEX = ROOT / "companion/src/main/resources/assets/cdg/textures/block"
MODELS = ROOT / "companion/src/main/resources/assets/cdg/models/block"


def hexc(value):
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16), 255)


BOLT = ["......", "...##.", "..##..", ".####.", "...##.", "..##..", "..#..."]
RING = [".####.", "#....#", "#....#", "#....#", "#....#", ".####."]
RUNE = ["#.##.#", ".#..#.", "##..##", "##..##", ".#..#.", "#.##.#"]

BLOCKS = {
    # name: (frame, base, speckle, motif, motif colour, motif template)
    "waystone_capacitor": ("23282e", "5b6670", "4d5862", BOLT, "f5d442"),
    "relay_gate": ("120a1f", "2a1646", "1d0f34", RING, "b45cff"),
    "rift_anchor": ("0a1418", "17323b", "10252d", RUNE, "3fe0d0"),
}


def block_pixels(frame, base, speckle, motif, glow):
    frame, base, speckle, glow = hexc(frame), hexc(base), hexc(speckle), hexc(glow)
    px = [[base] * 16 for _ in range(16)]
    for y in range(16):
        for x in range(16):
            if x in (0, 15) or y in (0, 15):
                px[y][x] = frame
            elif (x * 7 + y * 13 + x * y) % 5 == 0:
                px[y][x] = speckle
    # one-pixel lighter inner edge on the top and left, darker on the bottom and right
    for i in range(1, 15):
        px[1][i] = tuple(min(255, c + 22) if k < 3 else c for k, c in enumerate(px[1][i]))
        px[i][1] = tuple(min(255, c + 22) if k < 3 else c for k, c in enumerate(px[i][1]))
        px[14][i] = tuple(max(0, c - 22) if k < 3 else c for k, c in enumerate(px[14][i]))
        px[i][14] = tuple(max(0, c - 22) if k < 3 else c for k, c in enumerate(px[i][14]))
    ox, oy = (16 - len(motif[0])) // 2, (16 - len(motif)) // 2
    for y, row in enumerate(motif):
        for x, ch in enumerate(row):
            if ch == "#":
                px[oy + y][ox + x] = glow
    return px


def main():
    TEX.mkdir(parents=True, exist_ok=True)
    for name, (frame, base, speckle, motif, glow) in BLOCKS.items():
        (TEX / f"{name}.png").write_bytes(png_bytes(16, 16, block_pixels(frame, base, speckle, motif, glow)))
        model = {"parent": "minecraft:block/cube_all", "textures": {"all": f"cdg:block/{name}"}}
        (MODELS / f"{name}.json").write_text(json.dumps(model, indent=2) + "\n", encoding="utf-8", newline="\n")
    # Review sheet: 12x enlargement, nearest neighbour.
    scale = 12
    sheet = [[(60, 60, 60, 255)] * (16 * scale * len(BLOCKS)) for _ in range(16 * scale)]
    for i, (name, spec) in enumerate(BLOCKS.items()):
        pixels = block_pixels(*spec)
        for y in range(16):
            for x in range(16):
                for dy in range(scale):
                    for dx in range(scale):
                        sheet[y * scale + dy][i * 16 * scale + x * scale + dx] = pixels[y][x]
    out = ROOT / ".tmp" / "block-contact-sheet.png"
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(png_bytes(16 * scale * len(BLOCKS), 16 * scale, sheet))
    print(f"wrote {len(BLOCKS)} block textures; sheet {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
