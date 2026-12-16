"""Generates the original 16x16 placeholder item textures for the cdg gadgets (AD-019 follow-up).

Each item uses one hand-drawn ASCII template and a four-colour palette:
  o outline, m main, h highlight, s shadow, . transparent, x crack/dark accent.
Output: companion/src/main/resources/assets/cdg/textures/item/<name>.png, plus the item models.
Run with the project Python (standard library only). Pixels are original; no third-party art is used.
"""
import json
import pathlib
import struct
import sys
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
TEX = ROOT / "companion/src/main/resources/assets/cdg/textures/item"
MODELS = ROOT / "companion/src/main/resources/assets/cdg/models/item"

SHIELD = """
................
...oooooooooo...
..ohhhmmmmmmso..
..ohmmmmmmmmso..
..ohmmmmmmmmso..
..ohmmmxxmmmso..
..ohmmmxxmmmso..
..ohmmmmmmmmso..
..ohmmmmmmmmso..
...ohmmmmmmso...
...ohmmmmmmso...
....ohmmmmso....
.....ohmmso.....
......ohmso.....
.......oso......
................
"""

COIL = """
................
......oooo......
....ooohhmoo....
...ohhmmmmmso...
..ohmmooooomso..
..ohmo....omso..
.ohmo......omso.
.ohmo......omso.
.ohmo......omso.
.ohmo......omso.
..ohmo....omso..
..osmmooooommo..
...osmmmmmmso...
....ooosssooo...
......oooo......
................
"""

PLATE = """
................
..o..o....o..o..
.ohoohoo.ohooho.
.ohhmmmoommmhho.
..ohmmmmmmmmho..
..ohmmmmmmmmso..
.oohmmmxxmmmsoo.
.ohmmmmxxmmmmso.
.ohmmmmmmmmmmso.
.oohmmmmmmmmsoo.
..osmmmmmmmmso..
..osssmmmmsssso.
.ohoossmmssooho.
.o..o.osso.o..o.
................
................
"""

HEART = """
................
................
..oooo....oooo..
.ohhhmoo.ohhhmo.
.ohmmmmooommmmo.
.ohmmxmmmmxmmso.
.ohmmmxmmxmmmso.
.ohmmmmxxmmmmso.
..ohmmmxmmmmso..
...ohmmxmmmso...
....ohmmmmso....
.....ohmmso.....
......osso......
.......oo.......
................
................
"""

ORB = """
................
.....oooooo.....
...oohhhmmmoo...
..ohhhhmmmmmso..
.ohhhmmmmmmmmso.
.ohhmmmmmmmmmso.
.ohmmmmmmmmmmso.
.ohmmmmmmmmmmso.
.ohmmmmmmmmmmso.
.ohmmmmmmmmmsso.
.ohmmmmmmmmssso.
..osmmmmmmssso..
...ooosssssoo...
.....oooooo.....
................
................
"""

CELL = """
................
.....oooooo.....
.....ohhhmso....
...oooooooooo...
..ohhhmmmmmmso..
..ohmmmmmmmmso..
..ohmmxxxxmmso..
..ohmmxmmxmmso..
..ohmmxxxxmmso..
..ohmmmmmmmmso..
..ohmmmmmmmmso..
..ohmmmmmmmmso..
..osssssssssso..
...oooooooooo...
................
................
"""

CHARGE = """
................
.......oo.......
......ohmo......
.....ohhmmo.....
....ohhmmmmo....
...ohhmmmmmmo...
..ooohhmmmmsoo..
..ohhhhmmmsssso.
...oooohmmsooo..
......ohmmso....
.....ohmmmso....
....ohmmsso.....
....ohmsso......
.....oso........
......o.........
................
"""

# name -> (template, palette: outline, main, highlight, shadow, accent)
ITEMS = {
    "aegis_nullifier_1": (SHIELD, "2b2f36", "8a929c", "c9d0d8", "565d66", "1a1d22"),
    "aegis_nullifier_2": (SHIELD, "1d3a4a", "3fb7c9", "a9f0f7", "227485", "0e2530"),
    "aegis_nullifier_3": (SHIELD, "1c1620", "5a4a66", "9a86a8", "372c42", "0a070d"),
    "kinetic_dampener_1": (COIL, "1f3b1d", "5fb34a", "a6e68f", "357f2c", "112210"),
    "kinetic_dampener_2": (COIL, "5a3a0a", "e8a317", "ffd966", "b0740b", "3a2306"),
    "kinetic_dampener_3": (COIL, "3a1a4d", "b86ee0", "ecc7ff", "7f3fa8", "230c30"),
    "kinetic_ward": (PLATE, "34302c", "8d8579", "cfc7ba", "5c564d", "17140f"),
    "cracked_lifeline": (HEART, "3a1414", "b3453c", "e88a7c", "7a2823", "1a0808"),
    "lifeline_charm": (HEART, "5a3a0a", "e8c43c", "fff0a0", "b08a1c", "3a2306"),
    "phoenix_coil": (COIL, "5a1a05", "f0661a", "ffc24d", "b03a0a", "300c02"),
    "continuity_anchor": (ORB, "10223a", "3a78d6", "9fd0ff", "214a8f", "08111f"),
    "emp_charge": (CHARGE, "2b2b10", "d9d227", "fffb8a", "9a9418", "161608"),
    "gadget_cell": (CELL, "1d3a3a", "3fc9b0", "b3fff0", "1f8570", "0e2222"),
}


def png_bytes(width, height, pixels):
    """Encodes RGBA pixels (list of rows of (r, g, b, a)) as a PNG."""
    raw = b"".join(b"\x00" + b"".join(bytes(px) for px in row) for row in pixels)

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def render(template, palette):
    """Returns 16 rows of 16 RGBA tuples."""
    outline, main, high, shade, accent = palette
    colors = {"o": outline, "m": main, "h": high, "s": shade, "x": accent}
    rows = template.strip("\n").split("\n")
    assert len(rows) == 16 and all(len(r) == 16 for r in rows), "templates must be 16x16"
    out = []
    for row in rows:
        line = []
        for ch in row:
            if ch in colors:
                c = colors[ch]
                line.append((int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), 255))
            else:
                line.append((0, 0, 0, 0))
        out.append(line)
    return out


def main():
    TEX.mkdir(parents=True, exist_ok=True)
    tiles = {}
    for name, (template, *palette) in ITEMS.items():
        pixels = render(template, palette)
        tiles[name] = pixels
        (TEX / f"{name}.png").write_bytes(png_bytes(16, 16, pixels))
        model = {"parent": "minecraft:item/generated", "textures": {"layer0": f"cdg:item/{name}"}}
        (MODELS / f"{name}.json").write_text(json.dumps(model, indent=2) + "\n", encoding="utf-8", newline="\n")
    # Contact sheet for review: 7 per row, 8x nearest-neighbour enlargement on a grey background.
    scale, per_row = 8, 7
    rows_count = (len(tiles) + per_row - 1) // per_row
    width, height = 16 * scale * per_row, 16 * scale * rows_count
    sheet = [[(60, 60, 60, 255)] * width for _ in range(height)]
    for i, pixels in enumerate(tiles.values()):
        ox, oy = (i % per_row) * 16 * scale, (i // per_row) * 16 * scale
        for y in range(16):
            for x in range(16):
                px = pixels[y][x]
                if px[3]:
                    for dy in range(scale):
                        for dx in range(scale):
                            sheet[oy + y * scale + dy][ox + x * scale + dx] = px
    out = ROOT / ".tmp" / "item-contact-sheet.png"
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(png_bytes(width, height, sheet))
    print(f"wrote {len(tiles)} textures; contact sheet {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
