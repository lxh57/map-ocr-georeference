import os

from config import DST_CRS, GCP_CSV, GEO_TIF, MAP_PNG, OUT_DIR
from utils import ensure_dir, load_gcps, make_geotiff_from_gcps


def main() -> int:
    ensure_dir(OUT_DIR)
    if not os.path.exists(MAP_PNG):
        print("Missing map PNG. Run step1_render_pdf.py first.")
        return 2
    if not os.path.exists(GCP_CSV):
        print("Missing GCP CSV. Create GCPs before georeferencing.")
        return 3
    gcps = load_gcps(GCP_CSV)
    make_geotiff_from_gcps(MAP_PNG, gcps, GEO_TIF, DST_CRS)
    print(f"GeoTIFF: {GEO_TIF}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
