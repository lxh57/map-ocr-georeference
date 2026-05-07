from config import DPI, MAP_PNG, OUT_DIR, PAGE_INDEX, PDF_PATH, GCP_CSV
from utils import ensure_dir, render_pdf_to_png, write_gcp_template


def main() -> int:
    ensure_dir(OUT_DIR)
    render_pdf_to_png(PDF_PATH, PAGE_INDEX, DPI, MAP_PNG)
    write_gcp_template(GCP_CSV)
    print(f"Rendered: {MAP_PNG}")
    print(f"GCP template: {GCP_CSV}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
