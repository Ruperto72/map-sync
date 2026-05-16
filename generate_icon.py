# generate_icon.py
"""Kör en gång: python generate_icon.py  → skapar icon.ico i projektroten."""
from PIL import Image, ImageDraw
import struct
import io


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _render_active(px: int) -> Image.Image:
    """Ritar den gula Aktiv-ikonen i storleken px×px."""
    S = px * 4  # 4× supersampling för ICO-kvalitet vid alla storlekar
    color_hex = "#FFC107"
    rgb = _hex_to_rgb(color_hex)
    fill = (*rgb, 38)
    solid = (*rgb, 255)
    sc = S / 64  # skala relativt 64×64-geometrin

    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    folder_pts = [
        (int(6 * sc), int(20 * sc)), (int(10 * sc), int(16 * sc)),
        (int(26 * sc), int(16 * sc)), (int(30 * sc), int(12 * sc)),
        (int(54 * sc), int(12 * sc)), (int(58 * sc), int(16 * sc)),
        (int(58 * sc), int(52 * sc)), (int(54 * sc), int(56 * sc)),
        (int(20 * sc), int(56 * sc)), (int(6 * sc),  int(52 * sc)),
    ]
    stroke = max(2, int(3.5 * sc))
    draw.polygon(folder_pts, fill=fill)
    draw.line(folder_pts + [folder_pts[0]], fill=solid, width=stroke)

    cx, cy, r = int(32 * sc), int(36 * sc), int(13 * sc)
    bbox = [cx - r, cy - r, cx + r, cy + r]
    aw = max(2, int(3.5 * sc))
    draw.arc(bbox, start=180, end=360, fill=solid, width=aw)
    tip = int(7 * sc)
    draw.polygon([
        (cx - r, cy - tip), (cx - r, cy + tip), (cx - r + tip * 2, cy)
    ], fill=solid)
    draw.arc(bbox, start=0, end=180, fill=solid, width=aw)
    draw.polygon([
        (cx + r, cy - tip), (cx + r, cy + tip), (cx + r - tip * 2, cy)
    ], fill=solid)

    return img.resize((px, px), Image.LANCZOS)


def _create_ico_with_multiple_sizes(filename: str, sizes: list[int]) -> None:
    """Skapa en multi-resolution ICO-fil."""
    # Generera bilder för alla storlekar
    images_data = []
    for size in sizes:
        img = _render_active(size)
        png_bytes = io.BytesIO()
        img.save(png_bytes, format="PNG")
        images_data.append(png_bytes.getvalue())

    # Skriv ICO-fil med korrekt header och ICONDIRENTRY
    ico_data = b""
    ico_data += b"\x00\x00"  # Reserved
    ico_data += b"\x01\x00"  # Type = ICO
    ico_data += struct.pack("<H", len(sizes))  # Antal bilder

    # Skriv ICONDIRENTRY för varje bild
    offset = 6 + 16 * len(sizes)
    for size, png_data in zip(sizes, images_data):
        ico_data += bytes([size & 0xFF])  # Width
        ico_data += bytes([size & 0xFF])  # Height
        ico_data += b"\x00"  # Color count
        ico_data += b"\x00"  # Reserved
        ico_data += b"\x01\x00"  # Color planes
        ico_data += b"\x20\x00"  # Bits per pixel (32)
        ico_data += struct.pack("<I", len(png_data))  # Image size
        ico_data += struct.pack("<I", offset)  # Offset
        offset += len(png_data)

    # Lägg till alla bild-data
    for png_data in images_data:
        ico_data += png_data

    # Spara filen
    with open(filename, "wb") as f:
        f.write(ico_data)


if __name__ == "__main__":
    sizes = [16, 24, 32, 48, 64, 256]
    _create_ico_with_multiple_sizes("icon.ico", sizes)
    print("icon.ico skapad med storlekar:", sizes)
