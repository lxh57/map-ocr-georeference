import os

import pandas as pd
from PIL import Image, ImageDraw, ImageFont

from config import MAP_PNG, OUT_DIR, POINTS_CSV, VISUAL_MAP
from utils import ensure_dir


def main() -> int:
    ensure_dir(OUT_DIR)
    if not os.path.exists(MAP_PNG):
        print("Missing map PNG. Run step1_render_pdf.py first.")
        return 2
    if not os.path.exists(POINTS_CSV):
        print("Missing points CSV. Run step4_geolocate.py first.")
        return 3

    df = pd.read_csv(POINTS_CSV)
    img = Image.open(MAP_PNG).convert("RGBA")
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = ImageFont.load_default()

    for _, row in df.iterrows():
        x = int(round(row["pixel_x"]))
        y = int(round(row["pixel_y"]))
        label = str(row.get("label", ""))
        inside = row.get("inside_boundary", True)
        if inside:
            fill = (255, 215, 0, 180)
            outline = (255, 0, 0, 255)
            text_color = (255, 255, 255, 255)
        else:
            fill = (160, 160, 160, 160)
            outline = (90, 90, 90, 255)
            text_color = (220, 220, 220, 255)

        r = 14
        stroke = 4
        draw.ellipse([x - r, y - r, x + r, y + r], fill=fill, outline=outline, width=stroke)

        cross = r + 8
        draw.line([x - cross, y, x + cross, y], fill=outline, width=2)
        draw.line([x, y - cross, x, y + cross], fill=outline, width=2)

        if label:
            text = label
            if hasattr(draw, "textbbox"):
                bbox = draw.textbbox((0, 0), text, font=font)
                text_w = bbox[2] - bbox[0]
                text_h = bbox[3] - bbox[1]
            else:
                text_w, text_h = draw.textsize(text, font=font)

            pad = 3
            tx = x + r + 8
            ty = y - text_h // 2
            draw.rectangle(
                [tx - pad, ty - pad, tx + text_w + pad, ty + text_h + pad],
                fill=(0, 0, 0, 180),
                outline=outline,
                width=1,
            )
            draw.text((tx, ty), text, fill=text_color, font=font)

    out = Image.alpha_composite(img, overlay).convert("RGB")
    out.save(VISUAL_MAP)
    print(f"Overlay: {VISUAL_MAP}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
