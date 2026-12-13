"""Native-grid original pixel sources, PNG previews and resource checks.

Source JSON: {"palette":{".":[0,0,0,0],"x":[255,255,255,255]},
"rows":[".x", "xx"]}. Every row must have equal width. Source files and
outputs stay in the project root. No automatic aesthetic approval is implied.
"""
import argparse
import json
import math
import re
from pathlib import Path
import struct
import zlib

ROOT = Path(__file__).resolve().parents[2]
SIGNATURE = b"\x89PNG\r\n\x1a\n"


def local(value):
    path = (ROOT / value).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError("Path must stay inside the project")
    return path


def chunk(name, data):
    return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data) & 0xffffffff)


def write_png(path, rows):
    height = len(rows)
    width = len(rows[0])
    if not 1 <= width <= 4096 or not 1 <= height <= 4096 or any(len(row) != width for row in rows):
        raise ValueError("Image must be rectangular and at most 4096 pixels per side")
    raw = b"".join(b"\0" + bytes(channel for pixel in row for channel in pixel) for row in rows)
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as out:
        out.write(SIGNATURE + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def from_source(source):
    obj = json.loads(source.read_text(encoding="utf-8"))
    palette, rows = obj["palette"], obj["rows"]
    if not isinstance(palette, dict) or not isinstance(rows, list) or not rows:
        raise ValueError("Expected a nonempty palette and rows")
    colors = {}
    for symbol, rgba in palette.items():
        if not isinstance(symbol, str) or len(symbol) != 1 or not isinstance(rgba, list) or len(rgba) != 4 or any(type(c) is not int or not 0 <= c <= 255 for c in rgba):
            raise ValueError("Palette keys must be single characters and colors must be four bytes")
        colors[symbol] = tuple(rgba)
    if any(not isinstance(row, str) for row in rows):
        raise ValueError("Every row must be a string")
    return [[colors[c] for c in row] for row in rows]


def preview(rows, scale=8, repeat=1, background=(40, 40, 40)):
    if not 1 <= scale <= 32 or repeat not in (1, 3):
        raise ValueError("Scale must be 1..32 and repeat must be 1 or 3")
    out = []
    for row in rows * repeat:
        line = []
        for pixel in row * repeat:
            r, g, b, a = pixel
            rgb = tuple((v * a + bg * (255 - a) + 127) // 255 for v, bg in zip((r, g, b), background))
            line.extend([(rgb[0], rgb[1], rgb[2], 255)] * scale)
        out.extend([line] * scale)
    return out



def contact_sheet(sources, scale=8, columns=4, background=(40,40,40)):
    """Compose same-sized native-grid sources in input order with nearest-neighbor scaling."""
    if not sources or not 1 <= columns <= 16 or not 1 <= scale <= 32: raise ValueError("Provide sources, 1..16 columns and 1..32 scale")
    if any(not source or not source[0] for source in sources): raise ValueError("Empty contact sheet source")
    width, height = len(sources[0][0]), len(sources[0])
    if not width or any(len(image) != height or any(len(row) != width for row in image) for image in sources):
        raise ValueError("Contact sheet sources must be equally sized rectangles")
    columns = min(columns, len(sources))
    count_rows = (len(sources) + columns - 1) // columns
    cell_w, cell_h = width * scale, height * scale
    if cell_w * columns > 4096 or cell_h * count_rows > 4096: raise ValueError("Contact sheet exceeds 4096 pixels per side")
    blank = (background[0], background[1], background[2], 255)
    result = [[blank] * (cell_w * columns) for _ in range(cell_h * count_rows)]
    for i, source in enumerate(sources):
        img = preview(source, scale, 1, background)
        x, y = (i % columns) * cell_w, (i // columns) * cell_h
        for row_no, row in enumerate(img): result[y + row_no][x:x + cell_w] = row
    return result


def png_size(path):
    data = path.read_bytes()
    if data[:8] != SIGNATURE:
        raise ValueError("Invalid PNG signature")
    pos, header, idat, end = 8, None, False, False
    while pos + 12 <= len(data):
        size = struct.unpack(">I", data[pos:pos+4])[0]
        kind = data[pos+4:pos+8]
        stop = pos + 12 + size
        if stop > len(data): raise ValueError("Truncated PNG")
        payload = data[pos+8:stop-4]
        if zlib.crc32(kind + payload) & 0xffffffff != struct.unpack(">I", data[stop-4:stop])[0]: raise ValueError("PNG CRC mismatch")
        if pos == 8 and kind != b"IHDR": raise ValueError("Missing PNG header")
        if kind == b"IHDR":
            if header is not None or len(payload) != 13: raise ValueError("Invalid PNG header")
            header = struct.unpack(">IIBBBBB", payload)
        elif kind == b"IDAT": idat = True
        elif kind == b"IEND": end = True; pos = stop; break
        pos = stop
    if not header or not idat or not end or pos != len(data): raise ValueError("Incomplete PNG")
    w, h = header[:2]
    if not 0 < w <= 4096 or not 0 < h <= 4096: raise ValueError("Invalid image dimensions")
    return w, h


def animation(png, meta):
    width, height = png_size(png)
    data = json.loads(meta.read_text(encoding="utf-8"))
    settings = data.get("animation")
    if not isinstance(settings, dict): raise ValueError("Missing animation object")
    # Unspecified dimensions default to a square of the shorter image side.
    # If just one is specified, the other uses the corresponding image dimension.
    if "width" not in settings and "height" not in settings:
        frame_w = frame_h = min(width, height)
    else:
        frame_w = settings.get("width", width)
        frame_h = settings.get("height", height)
    if any(type(n) is not int or n <= 0 for n in (frame_w, frame_h)) or width % frame_w or height % frame_h:
        raise ValueError("Frame dimensions do not divide the PNG")
    count = width // frame_w * (height // frame_h)
    default_time = settings.get("frametime", 1)
    if type(default_time) is not int or default_time <= 0: raise ValueError("Invalid default frame time")
    frames = settings.get("frames", list(range(count)))
    if not isinstance(frames, list) or not frames: raise ValueError("Animation frames must be a nonempty list")
    for frame in frames:
        if type(frame) is int: index, duration = frame, default_time
        elif isinstance(frame, dict): index, duration = frame.get("index"), frame.get("time", default_time)
        else: raise ValueError("Invalid frame entry")
        if type(index) is not int or not 0 <= index < count or type(duration) is not int or duration <= 0:
            raise ValueError("Frame index or time out of range")
    return {"size": [width, height], "frame_size": [frame_w, frame_h], "available_frames": count, "declared_frames": len(frames), "visual_review": "PENDING"}



def model(model_path, assets_root, namespace):
    """Check local model texture references and UV form; report external/inherited items."""
    data = json.loads(model_path.read_text(encoding="utf-8"))
    textures = data.get("textures", {})
    if not isinstance(textures, dict): raise ValueError("Model textures must be an object")
    pending = set()
    checked = set()
    for name, value in textures.items():
        seen = {name}
        while isinstance(value, str) and value.startswith("#"):
            key = value[1:]
            if key in seen: raise ValueError("Cyclic texture alias")
            seen.add(key)
            if key not in textures:
                pending.add("inherited texture alias #" + key); value = None; break
            value = textures[key]
        if value is None: continue
        if not isinstance(value, str): raise ValueError("Invalid texture reference")
        parts = value.split(":", 1)
        ns, name = parts if len(parts) == 2 else ("minecraft", parts[0])
        if not re.fullmatch(r"[a-z0-9_.-]+", ns) or not re.fullmatch(r"[a-z0-9_./-]+", name) or any(part in ("", ".", "..") for part in name.split("/")):
            raise ValueError("Invalid texture resource location")
        if ns != namespace:
            pending.add("external texture " + value); continue
        target = (assets_root / ns / "textures" / (name + ".png")).resolve()
        if not target.is_relative_to(assets_root.resolve()) or not target.is_file():
            raise ValueError("Missing local texture " + value)
        png_size(target)
        checked.add(value)
    elements = data.get("elements", [])
    if not isinstance(elements, list): raise ValueError("Model elements must be an array")
    for element in elements:
        if not isinstance(element, dict) or not isinstance(element.get("faces", {}), dict): raise ValueError("Invalid model element")
        for face in element.get("faces", {}).values():
            if not isinstance(face, dict): raise ValueError("Invalid model face")
            if "uv" in face and (not isinstance(face["uv"], list) or len(face["uv"]) != 4 or any(type(v) not in (int, float) or not math.isfinite(v) for v in face["uv"])):
                raise ValueError("A face UV must contain four finite numbers")
            ref = face.get("texture")
            if isinstance(ref, str) and ref.startswith("#") and ref[1:] not in textures:
                pending.add("inherited texture alias " + ref)
    if data.get("parent"): pending.add("parent model " + str(data["parent"]))
    return {"local_textures_checked": sorted(checked), "pending_external_or_inherited": sorted(pending), "visual_review": "PENDING"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    edit = subs.add_parser("render", help="Render a native-grid JSON source without overwriting")
    edit.add_argument("source"); edit.add_argument("output")
    p = subs.add_parser("preview", help="Create nearest-neighbor review image")
    p.add_argument("source"); p.add_argument("output"); p.add_argument("--scale", type=int, default=8); p.add_argument("--repeat", type=int, choices=(1,3), default=1); p.add_argument("--background", choices=("dark", "light"), default="dark")
    a = subs.add_parser("animation", help="Validate .mcmeta dimensions and frame indices")
    a.add_argument("png"); a.add_argument("mcmeta")
    c = subs.add_parser("contact-sheet", help="Compose multiple native-grid sources in input order")
    c.add_argument("sources", nargs="+"); c.add_argument("--output", required=True); c.add_argument("--scale", type=int, default=8); c.add_argument("--columns", type=int, default=4); c.add_argument("--background", choices=("dark", "light"), default="dark")
    m = subs.add_parser("model", help="Check local texture paths and UV form; report inherited and external references")
    m.add_argument("model_json"); m.add_argument("assets_root"); m.add_argument("namespace")
    args = parser.parse_args()
    if args.command == "model":
        print(json.dumps(model(local(args.model_json), local(args.assets_root), args.namespace), indent=2)); return
    if args.command == "animation":
        print(json.dumps(animation(local(args.png), local(args.mcmeta)), indent=2)); return
    if args.command == "contact-sheet":
        sheets = [from_source(local(value)) for value in args.sources]
        rows = contact_sheet(sheets, args.scale, args.columns, (40,40,40) if args.background == "dark" else (230,230,230))
        write_png(local(args.output), rows)
        print(json.dumps({"output": args.output, "source_order": args.sources, "width": len(rows[0]), "height": len(rows), "visual_review": "PENDING"})); return
    rows = from_source(local(args.source))
    if not rows[0] or any(len(row) != len(rows[0]) for row in rows): raise ValueError("Rows must form a nonempty rectangle")
    if args.command == "preview":
        rows = preview(rows, args.scale, args.repeat, (40, 40, 40) if args.background == "dark" else (230, 230, 230))
    write_png(local(args.output), rows)
    print(json.dumps({"output": args.output, "width": len(rows[0]), "height": len(rows), "visual_review": "PENDING"}))


if __name__ == "__main__":
    main()
