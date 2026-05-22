from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "custom_components" / "proxmox_plus" / "brand"
SOURCE_LOGO = ROOT / "assets" / "proxmox_logo.png"
SOURCE_SVG = ROOT / "assets" / "logo_proxmox.svg"

ORANGE = (229, 112, 0, 255)
DARK = (16, 18, 22, 255)
LIGHT = (247, 249, 252, 255)
WHITE = (255, 255, 255, 255)


def font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def rounded_mask(width: int, height: int, radius: int) -> Image.Image:
    mask = Image.new("L", (width, height), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((0, 0, width - 1, height - 1), radius=radius, fill=255)
    return mask


def load_svg_mark_subpaths() -> list[tuple[tuple[int, int, int, int], list[list[tuple[float, float]]]]]:
    root = ET.parse(SOURCE_SVG).getroot()
    result: list[tuple[tuple[int, int, int, int], list[list[tuple[float, float]]]]] = []
    for path in root.findall(".//{http://www.w3.org/2000/svg}path"):
        style = path.attrib.get("style", "")
        fill = ORANGE if "#e57000" in style else (0, 0, 0, 255) if "#000000" in style else None
        if fill is None:
            continue
        subpaths = [
            subpath
            for subpath in parse_svg_path(path.attrib["d"])
            if subpath and max(point[0] for point in subpath) <= 80
        ]
        if subpaths:
            result.append((fill, subpaths))
    return result


def parse_svg_path(data: str) -> list[list[tuple[float, float]]]:
    tokens = re.findall(r"[MmLlHhVvCcZz]|[-+]?(?:\d*\.\d+|\d+)(?:[eE][-+]?\d+)?", data)
    index = 0
    command = ""
    current = (0.0, 0.0)
    start = (0.0, 0.0)
    subpath: list[tuple[float, float]] = []
    subpaths: list[list[tuple[float, float]]] = []

    def number() -> float:
        nonlocal index
        value = float(tokens[index])
        index += 1
        return value

    def is_command(token: str) -> bool:
        return bool(re.fullmatch(r"[MmLlHhVvCcZz]", token))

    while index < len(tokens):
        if is_command(tokens[index]):
            command = tokens[index]
            index += 1

        if command in ("M", "m"):
            x = number()
            y = number()
            if command == "m":
                x += current[0]
                y += current[1]
            if subpath:
                subpaths.append(subpath)
            current = start = (x, y)
            subpath = [current]
            command = "l" if command == "m" else "L"
        elif command in ("L", "l"):
            x = number()
            y = number()
            if command == "l":
                x += current[0]
                y += current[1]
            current = (x, y)
            subpath.append(current)
        elif command in ("H", "h"):
            x = number()
            if command == "h":
                x += current[0]
            current = (x, current[1])
            subpath.append(current)
        elif command in ("V", "v"):
            y = number()
            if command == "v":
                y += current[1]
            current = (current[0], y)
            subpath.append(current)
        elif command in ("C", "c"):
            x1, y1, x2, y2, x3, y3 = number(), number(), number(), number(), number(), number()
            if command == "c":
                x1 += current[0]
                y1 += current[1]
                x2 += current[0]
                y2 += current[1]
                x3 += current[0]
                y3 += current[1]
            p0 = current
            for step in range(1, 18):
                t = step / 17
                mt = 1 - t
                x = mt**3 * p0[0] + 3 * mt**2 * t * x1 + 3 * mt * t**2 * x2 + t**3 * x3
                y = mt**3 * p0[1] + 3 * mt**2 * t * y1 + 3 * mt * t**2 * y2 + t**3 * y3
                subpath.append((x, y))
            current = (x3, y3)
        elif command in ("Z", "z"):
            subpath.append(start)
            subpaths.append(subpath)
            subpath = []
            current = start
            command = ""
        else:
            raise RuntimeError(f"Unsupported SVG command: {command}")

    if subpath:
        subpaths.append(subpath)
    return subpaths


def render_real_mark(width: int, height: int, black: tuple[int, int, int, int] = (0, 0, 0, 255)) -> Image.Image:
    source = load_svg_mark_subpaths()
    all_points = [point for _, subpaths in source for subpath in subpaths for point in subpath]
    min_x = min(point[0] for point in all_points)
    max_x = max(point[0] for point in all_points)
    min_y = min(point[1] for point in all_points)
    max_y = max(point[1] for point in all_points)
    scale = min(width / (max_x - min_x), height / (max_y - min_y))
    out = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(out)
    offset_x = (width - (max_x - min_x) * scale) / 2
    offset_y = (height - (max_y - min_y) * scale) / 2
    for fill, subpaths in source:
        color = black if fill == (0, 0, 0, 255) else fill
        for subpath in subpaths:
            points = [
                (int((x - min_x) * scale + offset_x), int((y - min_y) * scale + offset_y))
                for x, y in subpath
            ]
            draw.polygon(points, fill=color)
    return out


def make_icon(size: int, dark: bool = False) -> Image.Image:
    bg = DARK if dark else LIGHT
    img = Image.new("RGBA", (size, size), bg)
    radius = int(size * 0.16)
    draw = ImageDraw.Draw(img)

    panel_pad = int(size * 0.08)
    draw.rounded_rectangle(
        (panel_pad, panel_pad, size - panel_pad, size - panel_pad),
        radius=radius,
        fill=(9, 11, 15, 255) if dark else WHITE,
        outline=(45, 49, 57, 255) if dark else (220, 225, 232, 255),
        width=max(1, int(size * 0.012)),
    )

    mark = render_real_mark(
        int(size * 0.64),
        int(size * 0.56),
        black=(0, 0, 0, 255),
    )
    img.alpha_composite(mark, (int(size * 0.18), int(size * 0.31)))

    badge = int(size * 0.18)
    bx = int(size * 0.69)
    by = int(size * 0.18)
    draw.ellipse((bx, by, bx + badge, by + badge), fill=ORANGE)
    plus_font = font(int(size * 0.14))
    box = draw.textbbox((0, 0), "+", font=plus_font)
    draw.text(
        (bx + badge / 2 - (box[2] - box[0]) / 2, by + badge / 2 - (box[3] - box[1]) / 2 - size * 0.02),
        "+",
        font=plus_font,
        fill=WHITE,
    )

    img.putalpha(rounded_mask(size, size, radius))
    return img


def make_logo(width: int, height: int, dark: bool = False) -> Image.Image:
    bg = DARK if dark else LIGHT
    fg = WHITE if dark else DARK
    img = Image.new("RGBA", (width, height), bg)
    draw = ImageDraw.Draw(img)

    mark = render_real_mark(
        int(height * 0.78),
        int(height * 0.58),
        black=(0, 0, 0, 255) if not dark else (245, 246, 248, 255),
    )
    img.alpha_composite(mark, (int(height * 0.14), int(height * 0.25)))

    title_font = font(int(height * 0.14))
    sub_font = font(int(height * 0.085), bold=False)
    x = int(height * 0.82)
    draw.text((x, int(height * 0.28)), "Proxmox Plus", font=title_font, fill=fg)
    draw.text((x, int(height * 0.57)), "Home Assistant", font=sub_font, fill=ORANGE)
    return img


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    assets = {
        "icon.png": make_icon(256, dark=False),
        "icon@2x.png": make_icon(512, dark=False),
        "dark_icon.png": make_icon(256, dark=True),
        "dark_icon@2x.png": make_icon(512, dark=True),
        "logo.png": make_logo(512, 256, dark=False),
        "logo@2x.png": make_logo(1024, 512, dark=False),
        "dark_logo.png": make_logo(512, 256, dark=True),
        "dark_logo@2x.png": make_logo(1024, 512, dark=True),
    }
    for name, image in assets.items():
        image.save(OUT / name)
        print(OUT / name)


if __name__ == "__main__":
    main()
