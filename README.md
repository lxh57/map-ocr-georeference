# Son Tra pipeline

Steps:
1) Render PDF to PNG and create GCP template.
2) Create GeoTIFF from GCPs.
	- OR: Create GeoTIFF from boundary bounds (approx).
3) Draw boundary overlay for alignment check.
4) OCR labels and export label CSV.
5) Convert labels to geographic points.
6) Visualize points on map image.

Outputs are written to the folder in config.py (OUT_DIR).

Georeference options:
- Accurate: step2_georef.py (requires GCPs)
- Approx: step2_georef_bounds.py (uses boundary bounds + padding)

Visualization:
- step5_visualize.py writes to the overlay image in config.py

Boundary overlay:
- step2_overlay_boundary_bounds.py writes boundary_overlay.png to help alignment
