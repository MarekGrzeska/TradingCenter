"""Draws assets/icon.png: three candles in the app's colours on its background. 1024x1024, no alpha (the App Store refuses
one; iOS rounds the corners itself). Pure standard library, so the icon can be regenerated anywhere: `python3 scripts/make-icon.py`."""
import struct
import zlib
from pathlib import Path

SIZE = 1024
BG, UP, DOWN, ACCENT = (0x14, 0x12, 0x0F), (0x4C, 0xC3, 0x8A), (0xF2, 0x64, 0x5A), (0x4D, 0xA3, 0xFF)
# (centre x, wick top, wick bottom, body top, body bottom, colour)
CANDLES = [(260, 470, 810, 540, 720, DOWN), (512, 320, 730, 390, 620, UP), (764, 170, 640, 240, 470, UP)]
WICK, BODY, RADIUS = 24, 170, 26

pixels = [bytearray(bytes(BG) * SIZE) for _ in range(SIZE)]


def blend(x: int, y: int, colour: tuple[int, int, int], coverage: float) -> None:
    row = pixels[y]
    for i, c in enumerate(colour):
        row[x * 3 + i] = round(row[x * 3 + i] * (1 - coverage) + c * coverage)


def rounded(x0: int, y0: int, x1: int, y1: int, r: int, colour: tuple[int, int, int]) -> None:
    """A rectangle with rounded corners; the corner pixels are covered by their distance to the arc's centre."""
    for y in range(y0, y1):
        for x in range(x0, x1):
            cx = min(max(x + 0.5, x0 + r), x1 - r)
            cy = min(max(y + 0.5, y0 + r), y1 - r)
            distance = ((x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2) ** 0.5
            coverage = min(1.0, max(0.0, r - distance + 0.5))
            if coverage > 0:
                blend(x, y, colour, coverage)


for centre, wick_top, wick_bottom, body_top, body_bottom, colour in CANDLES:
    rounded(centre - WICK // 2, wick_top, centre + WICK // 2, wick_bottom, WICK // 2, colour)
    rounded(centre - BODY // 2, body_top, centre + BODY // 2, body_bottom, RADIUS, colour)
# The ground the candles stand on, in the accent colour.
rounded(150, 850, SIZE - 150, 886, 18, ACCENT)


def chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


raw = b"".join(b"\x00" + bytes(row) for row in pixels)
png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
out = Path(__file__).resolve().parent.parent / "assets" / "icon.png"
out.write_bytes(png)
print(f"{out} ({len(png)} bytes)")
