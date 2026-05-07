import os

PDF_PATH = "BAN DO SONTRA1.pdf"
PAGE_INDEX = 0
DPI = 400

OUT_DIR = "son_tra_out"
MAP_PNG = os.path.join(OUT_DIR, "map_page.png")
GCP_CSV = "gcps_son_tra.csv"
GEO_TIF = os.path.join(OUT_DIR, "map_georef.tif")

BOUNDARY_GEOJSON = "phuong_son_tra.geojson"
DST_CRS = "EPSG:4326"

OCR_LANG = "vie"
MIN_CONF = 50
TESSERACT_PATH = "C:/Program Files/Tesseract-OCR/tesseract.exe"

OCR_USE_TILES = False
TILE_SIZE = 1600
TILE_OVERLAP = 100
TILE_SCALE = 1.0
OCR_PSM = 6

OCR_WORDS_CSV = os.path.join(OUT_DIR, "ocr_words.csv")
LABELS_CSV = os.path.join(OUT_DIR, "to_labels.csv")
POINTS_CSV = os.path.join(OUT_DIR, "to_points.csv")
POINTS_GEOJSON = os.path.join(OUT_DIR, "to_points.geojson")

VISUAL_MAP = os.path.join(OUT_DIR, "to_points_overlay.png")
BOUNDARY_OVERLAY = os.path.join(OUT_DIR, "boundary_overlay.png")
BOUNDARY_STROKE = 20
BOUNDARY_COLOR = (255, 0, 0, 220)
BOUNDARY_OUTLINE_STROKE = 20
BOUNDARY_OUTLINE_COLOR = (255, 255, 255, 220)
BOUNDARY_CROP_BBOX = None
MAP_PIXEL_BBOX = None

BOUNDS_SCALE = 0.42

BOUNDS_PAD_X = 0.02
BOUNDS_PAD_Y = 0.02
BOUNDS_SHIFT_LON = 0.0
BOUNDS_SHIFT_LAT = 0.0
SHIFT_METERS_EAST = -3575
SHIFT_METERS_NORTH = -2480
