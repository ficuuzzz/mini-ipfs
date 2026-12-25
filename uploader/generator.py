import random
from io import BytesIO

from PIL import Image, ImageDraw


def generate_image() -> bytes:
    width = 512
    height = 512

    image = Image.new("RGB", (width, height), (30, 40, 50))
    draw = ImageDraw.Draw(image)

    for _ in range(100):
        x1 = random.randint(0, width - 1)
        y1 = random.randint(0, height - 1)

        x2 = min(x1 + random.randint(10, 100), width - 1)
        y2 = min(y1 + random.randint(10, 100), height - 1)

        color = (
            random.randint(0, 255),
            random.randint(0, 255),
            random.randint(0, 255)
        )

        draw.rectangle((x1, y1, x2, y2), fill=color)

    buffer = BytesIO()
    image.save(buffer, format="PNG")

    return buffer.getvalue()
