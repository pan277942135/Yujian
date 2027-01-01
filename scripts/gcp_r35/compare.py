"""Private screenshot pairs and differences. No production access or baseline updates."""

import sys
from pathlib import Path
from PIL import Image, ImageChops

ref, actual = map(Path, sys.argv[1:])
dest = actual / "diff"
dest.mkdir(mode=0o700, exist_ok=True)
for width, height in [(1440, 930), (1024, 768), (390, 844)]:
    files = sorted(ref.glob(f"{width}-*.png"))
    assert len(files) == 15
    w = 240 if width > 390 else 114
    h = round(w * height / width)
    sheet = Image.new("RGB", (w * 6, h * 5))
    for i, f in enumerate(files):
        a, b = [Image.open(p).convert("RGB") for p in (f, actual / f.name)]
        assert a.size == b.size == (width, height)
        for j, im in enumerate([a, b]):
            sheet.paste(im.resize((w, h)), ((i % 3 * 2 + j) * w, i // 3 * h))
        diff = ImageChops.difference(a, b)
        diff.save(dest / f.name)
        pixel = diff.convert("L").histogram()
        print(f.stem, round(sum(pixel[16:]) * 100 / (width * height), 2))
    sheet.save(dest / f"{width}-pairs.png")
