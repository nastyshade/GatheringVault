from collections import deque
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[2] / "public" / "themes"
FILES = ["red-green.png", "red-blue.png", "blue-white.png", "red-white.png", "artifact.png", "multicolor.png"]

def is_background(pixel):
    r, g, b, _ = pixel
    return min(r, g, b) >= 215 and max(r, g, b) - min(r, g, b) <= 20

for name in FILES:
    path = ROOT / name
    image = Image.open(path).convert("RGBA")
    pixels = image.load()
    width, height = image.size
    queue = deque()
    seen = bytearray(width * height)
    for x in range(width):
        queue.append((x, 0)); queue.append((x, height - 1))
    for y in range(height):
        queue.append((0, y)); queue.append((width - 1, y))
    while queue:
        x, y = queue.popleft()
        index = y * width + x
        if seen[index] or not is_background(pixels[x, y]):
            continue
        seen[index] = 1
        pixels[x, y] = (*pixels[x, y][:3], 0)
        if x: queue.append((x - 1, y))
        if x + 1 < width: queue.append((x + 1, y))
        if y: queue.append((x, y - 1))
        if y + 1 < height: queue.append((x, y + 1))
    image.save(path, optimize=True)
    print(f"{name}: fond connecté rendu transparent")
