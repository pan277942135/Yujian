"""Small procedural exercise images based on the kit's synthetic.js geometry."""

from functools import lru_cache
from math import comb

from PIL import Image, ImageDraw, ImageOps


def bezier(*coords):
    pts = tuple(zip(coords[::2], coords[1::2]))
    degree = len(pts) - 1
    for step in range(41):
        t = step / 40
        yield tuple(
            round(
                sum(
                    val * comb(degree, i) * (1 - t) ** (degree - i) * t**i
                    for i, val in enumerate(axis)
                )
            )
            for axis in zip(*pts)
        )


@lru_cache(maxsize=6)
def _render(i):
    body = Image.new("RGBA", (640, 550))

    def poly(points, color, target=body):
        ImageDraw.Draw(target).polygon(
            [(320 + x, 275 + y) for x, y in points], fill=color
        )

    if i == 5:
        ImageDraw.Draw(body).ellipse((106, 215, 534, 335), fill="#85aca5")
    else:
        poly([*bezier(-104, -44, -43, -119, 40, -61), (-1, -39)], "#14464f")
        poly(
            [
                *bezier(145, -17, 195, -28, 237, -64),
                (222, 0),
                *bezier(237, 57, 190, 27, 145, 17),
            ],
            "#3d787a",
        )
        shape = Image.new("L", body.size)
        poly(
            [
                *bezier(-235, 0, -200, -80, -73, -73),
                *bezier(-73, -73, 52, -69, 90, -21, 164, -18),
                *bezier(164, 18, 65, 20, 18, 78, -90, 70),
                *bezier(-90, 70, -201, 64, -235, 0),
            ],
            255,
            shape,
        )
        grad = Image.new("RGB", (1, 550))
        for y in range(550):
            t = min(1, max(0, (y - 185) / 175))
            left, mid, right = (34, 76, 80), (128, 181, 174), (240, 219, 197)
            a, b, v = (left, mid, t / 0.6) if t < 0.6 else (mid, right, (t - 0.6) / 0.4)
            grad.putpixel((0, y), tuple(round(x + (z - x) * v) for x, z in zip(a, b)))
        body.paste(grad.resize(body.size), (0, 0), shape)
        poly([*bezier(-110, 6, -82, 43, -15, 50), (-72, 10)], "#447877")
        ink = ImageDraw.Draw(body)
        for r, color in ((13, "#e2c177"), (9, "#123541"), (6, "#070f1c")):
            ink.ellipse((143 - r, 258 - r, 143 + r, 258 + r), fill=color)
        ink.line(list(bezier(183, 232, 219, 267, 185, 314)), fill="#35565d", width=3)
        ink.line((87, 277, 124, 283), fill="#35565d", width=3)
    if i == 2:
        body = ImageOps.mirror(body)
    return body.rotate(
        (0, -90, 34, 180, 0, -20)[i],
        Image.Resampling.BICUBIC,
        translate=(129, 0) if i == 4 else None,
    )


def draw(index: int):
    body = _render(index % 6).copy()
    background = Image.new(
        "RGB", body.size, ("#e0eeec", "#23434a", "#d6e6f4", "#f7ede1")[index // 6 % 4]
    )
    background.paste(body, (0, 0), body.getchannel("A"))
    return background, body
