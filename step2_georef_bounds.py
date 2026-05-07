import math
import os

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.transform import Affine
from PIL import Image
from shapely.geometry import box

from config import (
    BOUNDARY_CROP_BBOX,
    BOUNDARY_GEOJSON,
    BOUNDS_SCALE,
    BOUNDS_PAD_X,
    BOUNDS_PAD_Y,
    BOUNDS_SHIFT_LAT,
    BOUNDS_SHIFT_LON,
    DST_CRS,
    GEO_TIF,
    MAP_PIXEL_BBOX,
    MAP_PNG,
    OUT_DIR,
    SHIFT_METERS_EAST,
    SHIFT_METERS_NORTH,
)
from utils import ensure_dir


def main() -> int:
    ensure_dir(OUT_DIR)
    if not os.path.exists(MAP_PNG):
        print("Missing map PNG. Run step1_render_pdf.py first.")
        return 2
    if not os.path.exists(BOUNDARY_GEOJSON):
        print("Missing boundary GeoJSON.")
        return 3

    boundary = gpd.read_file(BOUNDARY_GEOJSON)
    if boundary.crs is None:
        boundary = boundary.set_crs(DST_CRS)
    elif boundary.crs.to_string() != DST_CRS:
        boundary = boundary.to_crs(DST_CRS)

    if BOUNDARY_CROP_BBOX:
        minx_c, miny_c, maxx_c, maxy_c = BOUNDARY_CROP_BBOX
        crop_geom = box(minx_c, miny_c, maxx_c, maxy_c)
        boundary = boundary.copy()
        boundary["geometry"] = boundary.geometry.intersection(crop_geom)
        boundary = boundary[~boundary.is_empty]

    minx, miny, maxx, maxy = boundary.total_bounds
    dx = (maxx - minx) * BOUNDS_PAD_X
    dy = (maxy - miny) * BOUNDS_PAD_Y
    minx -= dx
    maxx += dx
    miny -= dy
    maxy += dy

    if BOUNDS_SHIFT_LON != 0.0 or BOUNDS_SHIFT_LAT != 0.0:
        minx += BOUNDS_SHIFT_LON
        maxx += BOUNDS_SHIFT_LON
        miny += BOUNDS_SHIFT_LAT
        maxy += BOUNDS_SHIFT_LAT

    if SHIFT_METERS_EAST != 0.0 or SHIFT_METERS_NORTH != 0.0:
        lat_center = (miny + maxy) / 2.0
        meters_per_deg = 111320.0
        lat_rad = math.radians(lat_center)
        cos_lat = math.cos(lat_rad)
        if abs(cos_lat) < 1e-6:
            cos_lat = 1e-6
        dlat = SHIFT_METERS_NORTH / meters_per_deg
        dlon = SHIFT_METERS_EAST / (meters_per_deg * cos_lat)
        minx += dlon
        maxx += dlon
        miny += dlat
        maxy += dlat

    if BOUNDS_SCALE != 1.0:
        cx = (minx + maxx) / 2.0
        cy = (miny + maxy) / 2.0
        half_w = (maxx - minx) * 0.5 * BOUNDS_SCALE
        half_h = (maxy - miny) * 0.5 * BOUNDS_SCALE
        minx = cx - half_w
        maxx = cx + half_w
        miny = cy - half_h
        maxy = cy + half_h

    img = Image.open(MAP_PNG)
    width, height = img.size
    arr = np.array(img)
    if arr.ndim == 2:
        arr = np.stack([arr] * 3, axis=-1)

    if MAP_PIXEL_BBOX and len(MAP_PIXEL_BBOX) == 4:
        x0, y0, x1, y1 = MAP_PIXEL_BBOX
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        map_w = max(1, x1 - x0)
        map_h = max(1, y1 - y0)
    else:
        x0, y0, x1, y1 = 0, 0, width, height
        map_w = width
        map_h = height

    pixel_width = (maxx - minx) / map_w
    pixel_height = -(maxy - miny) / map_h
    xoff = minx - x0 * pixel_width
    yoff = maxy - y0 * pixel_height
    transform = Affine(pixel_width, 0.0, xoff, 0.0, pixel_height, yoff)

    with rasterio.open(
        GEO_TIF,
        "w",
        driver="GTiff",
        height=height,
        width=width,
        count=3,
        dtype=arr.dtype,
        crs=DST_CRS,
        transform=transform,
    ) as dst:
        for i in range(3):
            dst.write(arr[:, :, i], i + 1)

    print(f"GeoTIFF (bounds): {GEO_TIF}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
