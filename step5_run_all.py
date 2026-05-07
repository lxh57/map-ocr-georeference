from step1_render_pdf import main as step1
from step2_georef import main as step2
from step3_ocr_labels import main as step3
from step4_geolocate import main as step4
from step5_visualize import main as step5


def main() -> int:
    code = step1()
    if code != 0:
        return code
    code = step2()
    if code != 0:
        return code
    code = step3()
    if code != 0:
        return code
    code = step4()
    if code != 0:
        return code
    return step5()


if __name__ == "__main__":
    raise SystemExit(main())
