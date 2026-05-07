import os

from config import (
    GEO_TIF,
    LABELS_CSV,
    MIN_CONF,
    OCR_LANG,
    OCR_PSM,
    OCR_USE_TILES,
    OCR_WORDS_CSV,
    OUT_DIR,
    TESSERACT_PATH,
    TILE_OVERLAP,
    TILE_SCALE,
    TILE_SIZE,
)
from utils import (
    dedupe_labels,
    ensure_dir,
    ensure_tesseract,
    extract_to_labels,
    ocr_words,
    ocr_words_tiled,
    prepare_ocr_image,
    raster_to_uint8_image,
    save_labels,
    save_ocr_words,
)


def main() -> int:
    ensure_dir(OUT_DIR)
    if not os.path.exists(GEO_TIF):
        print("Missing GeoTIFF. Run step2_georef.py first.")
        return 2

    ensure_tesseract(TESSERACT_PATH or None)

    raster_img = raster_to_uint8_image(GEO_TIF)
    ocr_ready = prepare_ocr_image(raster_img)
    if OCR_USE_TILES:
        words = ocr_words_tiled(
            ocr_ready,
            OCR_LANG,
            MIN_CONF,
            TILE_SIZE,
            TILE_OVERLAP,
            TILE_SCALE,
            OCR_PSM,
        )
    else:
        config = f"--psm {OCR_PSM}" if OCR_PSM else ""
        words = ocr_words(ocr_ready, OCR_LANG, MIN_CONF, config=config)
    labels = extract_to_labels(words)
    labels = dedupe_labels(labels)

    if not labels:
        print("No 'To' labels found. Try lower MIN_CONF or higher DPI.")
        save_ocr_words(words, OCR_WORDS_CSV)
        return 3

    save_ocr_words(words, OCR_WORDS_CSV)
    save_labels(labels, LABELS_CSV)
    print(f"Labels: {LABELS_CSV}")
    print(f"OCR words: {OCR_WORDS_CSV}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
