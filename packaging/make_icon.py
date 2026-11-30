"""Gera o ícone do Performer (performer/assets/icon.ico e icon.png). Uso: python build/make_icon.py"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "performer" / "assets"
SIZE = 512


def draw() -> Image.Image:
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Fundo: quadrado arredondado com degradê vermelho
    top, bottom = (240, 82, 87), (186, 32, 40)
    mask = Image.new("L", (SIZE, SIZE), 0)
    ImageDraw.Draw(mask).rounded_rectangle([16, 16, SIZE - 16, SIZE - 16], radius=110, fill=255)
    grad = Image.new("RGBA", (SIZE, SIZE))
    gd = ImageDraw.Draw(grad)
    for y in range(SIZE):
        t = y / SIZE
        gd.line([(0, y), (SIZE, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)) + (255,))
    img.paste(grad, (0, 0), mask)
    # Letra P
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 360)
    except OSError:
        font = ImageFont.load_default()
    d.text((SIZE * 0.47, SIZE * 0.5), "P", font=font, fill=(255, 255, 255, 255), anchor="mm")
    # Raio (desempenho) no canto
    bolt = [(372, 250), (318, 352), (360, 352), (330, 446), (420, 322), (376, 322), (404, 250)]
    d.polygon(bolt, fill=(255, 214, 102, 255), outline=(150, 30, 36, 255))
    return img


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    img = draw()
    img.resize((256, 256), Image.LANCZOS).save(ASSETS / "icon.png")
    img.save(ASSETS / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("ícone gerado em", ASSETS)


if __name__ == "__main__":
    main()
