import csv
import os
import re
import unicodedata
from dataclasses import dataclass

import fitz  # PyMuPDF
import numpy as np
import pandas as pd
import rasterio
from rasterio.control import GroundControlPoint
from rasterio.transform import from_gcps
from shapely.geometry import Point
import geopandas as gpd
from PIL import Image
import pytesseract

try:
    import cv2  # type: ignore
except Exception:
    cv2 = None


@dataclass
class WordBox:
    text: str
    conf: float
    left: int
    top: int
    width: int
    height: int
    line_key: tuple


@dataclass
class LabelBox:
    label: str
    conf: float
    left: int
    top: int
    width: int
    height: int


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def strip_accents(text: str) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in text if not unicodedata.combining(ch))


def normalize_token(text: str) -> str:
    text = strip_accents(text)
    text = text.lower().strip()
    text = re.sub(r"\s+", " ", text)
    return text


def render_pdf_to_png(pdf_path: str, page_index: int, dpi: int, out_path: str) -> str:
    doc = fitz.open(pdf_path)
    if page_index < 0 or page_index >= len(doc):
        raise ValueError(f"page_index out of range: {page_index}")
    page = doc.load_page(page_index)
    pix = page.get_pixmap(dpi=dpi, alpha=False)
    pix.save(out_path)
    return out_path


def write_gcp_template(csv_path: str) -> None:
    if os.path.exists(csv_path):
        return
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        f.write("# pixel_x,pixel_y,lon,lat\n")
        f.write("# Example: 1234,567,108.25012,16.10543\n")
        f.write("pixel_x,pixel_y,lon,lat\n")


def load_gcps(csv_path: str) -> list[GroundControlPoint]:
    gcps: list[GroundControlPoint] = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = None
        for row in reader:
            if not row:
                continue
            if row[0].strip().startswith("#"):
                continue
            if header is None:
                header = [c.strip() for c in row]
                continue
            if len(row) < 4:
                continue
            pixel_x, pixel_y, lon, lat = [float(v.strip()) for v in row[:4]]
            gcp = GroundControlPoint(row=pixel_y, col=pixel_x, x=lon, y=lat)
            gcps.append(gcp)

    if len(gcps) < 3:
        raise ValueError("Need at least 3 GCP points for affine transform.")
    return gcps


def make_geotiff_from_gcps(image_path: str, gcps: list[GroundControlPoint], out_tif: str, dst_crs: str) -> str:
    img = Image.open(image_path)
    arr = np.array(img)
    if arr.ndim == 2:
        arr = np.stack([arr] * 3, axis=-1)
    height, width = arr.shape[:2]

    transform = from_gcps(gcps)

    with rasterio.open(
        out_tif,
        "w",
        driver="GTiff",
        height=height,
        width=width,
        count=3,
        dtype=arr.dtype,
        crs=dst_crs,
        transform=transform,
    ) as dst:
        for i in range(3):
            dst.write(arr[:, :, i], i + 1)

    return out_tif


def raster_to_uint8_image(raster_path: str) -> np.ndarray:
    with rasterio.open(raster_path) as src:
        data = src.read(out_dtype=np.float32)
    if data.ndim == 3:
        data = np.transpose(data[:3, :, :], (1, 2, 0))
    else:
        data = data[:, :, None]

    vmin = np.nanmin(data)
    vmax = np.nanmax(data)
    if vmax <= vmin:
        scaled = np.zeros_like(data, dtype=np.uint8)
    else:
        scaled = (255.0 * (data - vmin) / (vmax - vmin)).clip(0, 255).astype(np.uint8)

    if scaled.shape[2] == 1:
        scaled = np.repeat(scaled, 3, axis=2)

    return scaled


def prepare_ocr_image(image_array: np.ndarray) -> np.ndarray:
    if cv2 is None:
        return image_array

    gray = cv2.cvtColor(image_array, cv2.COLOR_BGR2GRAY)
    gray = cv2.medianBlur(gray, 3)
    thr = cv2.adaptiveThreshold(
        gray,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        15,
    )
    return cv2.cvtColor(thr, cv2.COLOR_GRAY2BGR)


def ensure_tesseract(tesseract_path: str | None) -> None:
    if tesseract_path:
        pytesseract.pytesseract.tesseract_cmd = tesseract_path
    try:
        _ = pytesseract.get_tesseract_version()
    except Exception as exc:
        raise RuntimeError(
            "Tesseract is not available. Install it and optionally set --tesseract-path."
        ) from exc


def ocr_words(image_array: np.ndarray, lang: str, min_conf: int, config: str = "") -> list[WordBox]:
    data = pytesseract.image_to_data(
        image_array,
        output_type=pytesseract.Output.DICT,
        lang=lang,
        config=config,
    )
    words: list[WordBox] = []
    n = len(data.get("text", []))
    for i in range(n):
        text = data["text"][i]
        if not text or not text.strip():
            continue
        conf = float(data["conf"][i])
        if conf < min_conf:
            continue
        left = int(data["left"][i])
        top = int(data["top"][i])
        width = int(data["width"][i])
        height = int(data["height"][i])
        line_key = (
            int(data.get("block_num", [0])[i]),
            int(data.get("par_num", [0])[i]),
            int(data.get("line_num", [0])[i]),
        )
        words.append(WordBox(text=text, conf=conf, left=left, top=top, width=width, height=height, line_key=line_key))
    return words


def resize_image(image_array: np.ndarray, scale: float) -> np.ndarray:
    if abs(scale - 1.0) < 1e-6:
        return image_array
    height, width = image_array.shape[:2]
    new_w = max(1, int(round(width * scale)))
    new_h = max(1, int(round(height * scale)))
    if cv2 is not None:
        return cv2.resize(image_array, (new_w, new_h), interpolation=cv2.INTER_CUBIC)
    img = Image.fromarray(image_array)
    img = img.resize((new_w, new_h), resample=Image.BICUBIC)
    return np.array(img)


def ocr_words_tiled(
    image_array: np.ndarray,
    lang: str,
    min_conf: int,
    tile_size: int,
    overlap: int,
    scale: float,
    psm: int | None,
) -> list[WordBox]:
    height, width = image_array.shape[:2]
    if tile_size <= 0:
        tile_size = max(width, height)
    if overlap < 0:
        overlap = 0

    step = max(1, tile_size - overlap)
    config = f"--psm {psm}" if psm else ""
    words: list[WordBox] = []

    for y in range(0, height, step):
        for x in range(0, width, step):
            tile = image_array[y : y + tile_size, x : x + tile_size]
            if tile.size == 0:
                continue
            tile_scaled = resize_image(tile, scale)
            data = pytesseract.image_to_data(
                tile_scaled,
                output_type=pytesseract.Output.DICT,
                lang=lang,
                config=config,
            )
            n = len(data.get("text", []))
            for i in range(n):
                text = data["text"][i]
                if not text or not text.strip():
                    continue
                conf = float(data["conf"][i])
                if conf < min_conf:
                    continue
                left = int(data["left"][i])
                top = int(data["top"][i])
                box_w = int(data["width"][i])
                box_h = int(data["height"][i])

                left = int(left / scale) + x
                top = int(top / scale) + y
                box_w = int(box_w / scale)
                box_h = int(box_h / scale)

                line_key = (
                    int(data.get("block_num", [0])[i]),
                    int(data.get("par_num", [0])[i]),
                    int(data.get("line_num", [0])[i]),
                    y,
                    x,
                )
                words.append(
                    WordBox(
                        text=text,
                        conf=conf,
                        left=left,
                        top=top,
                        width=box_w,
                        height=box_h,
                        line_key=line_key,
                    )
                )

    return words


def extract_to_labels(words: list[WordBox]) -> list[LabelBox]:
    by_line: dict[tuple, list[WordBox]] = {}
    for w in words:
        by_line.setdefault(w.line_key, []).append(w)

    labels: list[LabelBox] = []
    digits_re = re.compile(r"^\d{1,4}$")
    combo_re = re.compile(r"^to\s*\d{1,4}$")
    compact_re = re.compile(r"^to\d{1,4}$")

    for line_key, line_words in by_line.items():
        line_words = sorted(line_words, key=lambda w: w.left)
        for i, w in enumerate(line_words):
            text_norm = normalize_token(w.text)
            if not text_norm:
                continue

            if compact_re.match(text_norm):
                number = text_norm.replace("to", "", 1).strip()
                labels.append(
                    LabelBox(
                        label=f"To {number}",
                        conf=w.conf,
                        left=w.left,
                        top=w.top,
                        width=w.width,
                        height=w.height,
                    )
                )
                continue

            if combo_re.match(text_norm):
                number = text_norm.replace("to", "", 1).strip()
                labels.append(
                    LabelBox(
                        label=f"To {number}",
                        conf=w.conf,
                        left=w.left,
                        top=w.top,
                        width=w.width,
                        height=w.height,
                    )
                )
                continue

            if text_norm in {"to", "to."} and i + 1 < len(line_words):
                nxt = line_words[i + 1]
                nxt_norm = normalize_token(nxt.text)
                if digits_re.match(nxt_norm):
                    label = LabelBox(
                        label=f"To {nxt_norm}",
                        conf=min(w.conf, nxt.conf),
                        left=w.left,
                        top=w.top,
                        width=w.width,
                        height=w.height,
                    )
                    label = merge_bbox(label, nxt)
                    labels.append(label)

    return labels


def merge_bbox(a: LabelBox, b: WordBox) -> LabelBox:
    left = min(a.left, b.left)
    top = min(a.top, b.top)
    right = max(a.left + a.width, b.left + b.width)
    bottom = max(a.top + a.height, b.top + b.height)
    return LabelBox(
        label=a.label,
        conf=min(a.conf, b.conf),
        left=left,
        top=top,
        width=right - left,
        height=bottom - top,
    )


def dedupe_labels(labels: list[LabelBox], dist_px: float = 20.0) -> list[LabelBox]:
    kept: list[LabelBox] = []
    for lb in labels:
        cx = lb.left + lb.width / 2
        cy = lb.top + lb.height / 2
        duplicate = False
        for kb in kept:
            kx = kb.left + kb.width / 2
            ky = kb.top + kb.height / 2
            if lb.label == kb.label and ((cx - kx) ** 2 + (cy - ky) ** 2) ** 0.5 <= dist_px:
                if lb.conf > kb.conf:
                    kb.left = lb.left
                    kb.top = lb.top
                    kb.width = lb.width
                    kb.height = lb.height
                    kb.conf = lb.conf
                duplicate = True
                break
        if not duplicate:
            kept.append(lb)
    return kept


def labels_to_geodataframe(labels: list[LabelBox], raster_path: str, crs: str) -> gpd.GeoDataFrame:
    rows = []
    with rasterio.open(raster_path) as src:
        transform = src.transform
        for lb in labels:
            col = lb.left + lb.width / 2.0
            row = lb.top + lb.height / 2.0
            x, y = transform * (col, row)
            rows.append(
                {
                    "label": lb.label,
                    "conf": lb.conf,
                    "pixel_x": col,
                    "pixel_y": row,
                    "lon": x,
                    "lat": y,
                    "geometry": Point(x, y),
                }
            )

    gdf = gpd.GeoDataFrame(rows, geometry="geometry", crs=crs)
    return gdf


def filter_inside_boundary(gdf_points: gpd.GeoDataFrame, boundary_path: str) -> gpd.GeoDataFrame:
    boundary = gpd.read_file(boundary_path)
    if boundary.crs is None:
        boundary = boundary.set_crs(gdf_points.crs)
    elif boundary.crs != gdf_points.crs:
        boundary = boundary.to_crs(gdf_points.crs)
    union_geom = boundary.unary_union
    gdf_points["inside_boundary"] = gdf_points.geometry.within(union_geom)
    return gdf_points


def save_ocr_words(words: list[WordBox], out_csv: str) -> None:
    df = pd.DataFrame(
        [
            {
                "text": w.text,
                "conf": w.conf,
                "left": w.left,
                "top": w.top,
                "width": w.width,
                "height": w.height,
                "line_key": str(w.line_key),
            }
            for w in words
        ]
    )
    df.to_csv(out_csv, index=False)


def save_labels(labels: list[LabelBox], out_csv: str) -> None:
    df = pd.DataFrame(
        [
            {
                "label": lb.label,
                "conf": lb.conf,
                "left": lb.left,
                "top": lb.top,
                "width": lb.width,
                "height": lb.height,
                "pixel_x": lb.left + lb.width / 2.0,
                "pixel_y": lb.top + lb.height / 2.0,
            }
            for lb in labels
        ]
    )
    df.to_csv(out_csv, index=False)


def load_labels_csv(labels_csv: str) -> list[LabelBox]:
    df = pd.read_csv(labels_csv)
    labels: list[LabelBox] = []
    for _, row in df.iterrows():
        labels.append(
            LabelBox(
                label=str(row["label"]),
                conf=float(row["conf"]),
                left=int(row["left"]),
                top=int(row["top"]),
                width=int(row["width"]),
                height=int(row["height"]),
            )
        )
    return labels
