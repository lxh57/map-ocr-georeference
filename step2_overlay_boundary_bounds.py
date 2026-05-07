import math
import os

import geopandas as gpd
from PIL import Image, ImageDraw
from shapely.geometry import box

from config import (
    BOUNDARY_COLOR,
    BOUNDARY_CROP_BBOX,
    BOUNDARY_GEOJSON,
    BOUNDARY_OVERLAY,
    BOUNDARY_OUTLINE_COLOR,
    BOUNDARY_OUTLINE_STROKE,
    BOUNDARY_STROKE,
    BOUNDS_SCALE,
    BOUNDS_PAD_X,
    BOUNDS_PAD_Y,
    BOUNDS_SHIFT_LAT,
    BOUNDS_SHIFT_LON,
    DST_CRS,
    MAP_PIXEL_BBOX,
    MAP_PNG,
    OUT_DIR,
    SHIFT_METERS_EAST,
    SHIFT_METERS_NORTH,
)
from utils import ensure_dir


def apply_bounds_shift(minx: float, miny: float, maxx: float, maxy: float) -> tuple[float, float, float, float]:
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

    return minx, miny, maxx, maxy


def apply_bounds_scale(minx: float, miny: float, maxx: float, maxy: float) -> tuple[float, float, float, float]:
    if BOUNDS_SCALE == 1.0:
        return minx, miny, maxx, maxy
    cx = (minx + maxx) / 2.0
    cy = (miny + maxy) / 2.0
    half_w = (maxx - minx) * 0.5 * BOUNDS_SCALE
    half_h = (maxy - miny) * 0.5 * BOUNDS_SCALE
    return cx - half_w, cy - half_h, cx + half_w, cy + half_h


def get_map_pixel_bbox(width: int, height: int) -> tuple[int, int, int, int]:
    if MAP_PIXEL_BBOX and len(MAP_PIXEL_BBOX) == 4:
        x0, y0, x1, y1 = MAP_PIXEL_BBOX
        return int(x0), int(y0), int(x1), int(y1)
    return 0, 0, width, height


def lonlat_to_px(
    lon: float,
    lat: float,
    minx: float,
    miny: float,
    maxx: float,
    maxy: float,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
) -> tuple[int, int]:
    if maxx == minx or maxy == miny:
        return 0, 0
    width = max(1, x1 - x0)
    height = max(1, y1 - y0)
    x = x0 + (lon - minx) / (maxx - minx) * width
    y = y0 + (maxy - lat) / (maxy - miny) * height
    return int(round(x)), int(round(y))


def draw_ring(
    draw: ImageDraw.ImageDraw,
    ring,
    minx: float,
    miny: float,
    maxx: float,
    maxy: float,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
) -> None:
    pts = [lonlat_to_px(x, y, minx, miny, maxx, maxy, x0, y0, x1, y1) for x, y in ring]
    if len(pts) < 2:
        return
    if BOUNDARY_OUTLINE_STROKE > 0:
        draw.line(pts, fill=BOUNDARY_OUTLINE_COLOR, width=BOUNDARY_OUTLINE_STROKE)
    draw.line(pts, fill=BOUNDARY_COLOR, width=BOUNDARY_STROKE)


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
    minx, miny, maxx, maxy = apply_bounds_shift(minx, miny, maxx, maxy)
    minx, miny, maxx, maxy = apply_bounds_scale(minx, miny, maxx, maxy)

    img = Image.open(MAP_PNG).convert("RGBA")
    width, height = img.size
    x0, y0, x1, y1 = get_map_pixel_bbox(width, height)
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    for geom in boundary.geometry:
        if geom is None or geom.is_empty:
            continue
        geom_type = geom.geom_type
        if geom_type == "Polygon":
            draw_ring(draw, geom.exterior.coords, minx, miny, maxx, maxy, x0, y0, x1, y1)
            for interior in geom.interiors:
                draw_ring(draw, interior.coords, minx, miny, maxx, maxy, x0, y0, x1, y1)
        elif geom_type == "MultiPolygon":
            for poly in geom.geoms:
                draw_ring(draw, poly.exterior.coords, minx, miny, maxx, maxy, x0, y0, x1, y1)
                for interior in poly.interiors:
                    draw_ring(draw, interior.coords, minx, miny, maxx, maxy, x0, y0, x1, y1)

    out = Image.alpha_composite(img, overlay).convert("RGB")
    out.save(BOUNDARY_OVERLAY)
    print(f"Boundary overlay: {BOUNDARY_OVERLAY}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
