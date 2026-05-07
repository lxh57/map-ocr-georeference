import os

from config import BOUNDARY_GEOJSON, DST_CRS, GEO_TIF, LABELS_CSV, OUT_DIR, POINTS_CSV, POINTS_GEOJSON
from utils import filter_inside_boundary, labels_to_geodataframe, load_labels_csv


def main() -> int:
    if not os.path.exists(GEO_TIF):
        print("Missing GeoTIFF. Run step2_georef.py first.")
        return 2
    if not os.path.exists(LABELS_CSV):
        print("Missing labels. Run step3_ocr_labels.py first.")
        return 3

    labels = load_labels_csv(LABELS_CSV)
    gdf = labels_to_geodataframe(labels, GEO_TIF, DST_CRS)

    if BOUNDARY_GEOJSON and os.path.exists(BOUNDARY_GEOJSON):
        gdf = filter_inside_boundary(gdf, BOUNDARY_GEOJSON)

    gdf.drop(columns=["geometry"]).to_csv(POINTS_CSV, index=False)
    gdf.to_file(POINTS_GEOJSON, driver="GeoJSON")

    print(f"Points: {POINTS_CSV}")
    print(f"GeoJSON: {POINTS_GEOJSON}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
