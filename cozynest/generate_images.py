"""Creates 10 placeholder product pictures (product-01.png ... product-10.png).
Run once:  pip install pillow   then   python generate_images.py
Want real photos? Download royalty-free images (Unsplash / Pexels) and save
them with the SAME file names, replacing these placeholders."""
import os
from PIL import Image, ImageDraw, ImageFont

PRODUCTS = ["Boho Macrame Wall Hanging", "Abstract Canvas Painting", "Rattan Pendant Lamp",
            "Warm Glow Table Lamp", "Velvet Cushion Cover Set", "Chunky Knit Throw Blanket",
            "Ceramic Vase - Matte Sage", "Terracotta Planter Set", "Jute Round Rug", "Wooden Wall Clock"]
COLORS = [(107, 143, 113), (200, 100, 60), (190, 150, 90), (222, 184, 135), (150, 100, 110),
          (140, 120, 100), (130, 160, 140), (190, 110, 80), (200, 175, 130), (120, 90, 70)]

os.makedirs("static/img", exist_ok=True)
try:
    font = ImageFont.load_default(size=34)
except TypeError:
    font = ImageFont.load_default()

for i, (name, base) in enumerate(zip(PRODUCTS, COLORS), start=1):
    img = Image.new("RGB", (600, 600), base)
    draw = ImageDraw.Draw(img)
    for y in range(600):  # soft vertical gradient
        shade = int(60 * y / 600)
        draw.line([(0, y), (600, y)], fill=tuple(max(0, c - shade) for c in base))
    draw.rounded_rectangle((60, 200, 540, 400), radius=24, fill=(255, 255, 255))
    words, lines, line = name.split(), [], ""
    for w in words:
        if len(line + " " + w) > 20 and line:
            lines.append(line); line = w
        else:
            line = (line + " " + w).strip()
    lines.append(line)
    y = 300 - 20 * len(lines)
    for ln in lines:
        w = draw.textlength(ln, font=font)
        draw.text(((600 - w) / 2, y), ln, fill=(43, 43, 43), font=font)
        y += 44
    img.save(f"static/img/product-{i:02d}.png")
print("Created 10 images in static/img")
