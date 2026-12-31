"""Generate crisp synthetic Before/After sample photos with real EXIF GPS & Timestamps for Ext 04 Demo."""
from __future__ import annotations

from pathlib import Path
import random

from PIL import Image, ImageDraw, ImageFilter

OUT_DIR = Path(__file__).resolve().parents[1] / "app" / "static" / "img" / "forensic_samples"


def _make_exif(lat: float, lng: float, dt_str: str) -> bytes:
    exif = Image.Exif()
    exif[306] = dt_str  # DateTime
    exif[36867] = dt_str  # DateTimeOriginal

    def _to_dms(val: float):
        av = abs(val)
        d = int(av)
        m = int((av - d) * 60)
        s = round(((av - d) * 60 - m) * 60, 2)
        return (d, m, s)

    gps_ifd = {
        1: "N" if lat >= 0 else "S",
        2: _to_dms(lat),
        3: "E" if lng >= 0 else "W",
        4: _to_dms(lng),
    }
    exif[0x8825] = gps_ifd
    return exif.tobytes()


def _draw_road_base(seed: int, repaired: bool) -> Image.Image:
    rng = random.Random(seed)
    img = Image.new("RGB", (640, 420), (130, 175, 220))
    d = ImageDraw.Draw(img)
    # Sky + buildings silhouette
    d.rectangle([0, 0, 640, 150], fill=(142, 188, 228))
    for bx in range(10, 620, 78):
        bh = rng.randint(45, 95)
        d.rectangle([bx, 150 - bh, bx + 58, 150], fill=(215, 205, 190), outline=(120, 115, 110))
    # Road surface with perspective trapezoid
    d.polygon([(0, 420), (640, 420), (520, 150), (120, 150)], fill=(72, 76, 82))
    # Texture pebbles
    for _ in range(900):
        px, py = rng.randint(40, 600), rng.randint(155, 415)
        shade = rng.randint(55, 102)
        d.rectangle([px, py, px + 2, py + 2], fill=(shade, shade, shade + 2))
    # Yellow side curbs
    d.line([(120, 150), (18, 420)], fill=(235, 190, 45), width=7)
    d.line([(520, 150), (622, 420)], fill=(235, 190, 45), width=7)

    if not repaired:
        # Large muddy pothole + water + warning cones
        d.ellipse([195, 240, 445, 365], fill=(42, 34, 28), outline=(25, 20, 16), width=5)
        d.ellipse([225, 265, 410, 345], fill=(82, 68, 48))
        d.polygon([(145, 345), (165, 285), (185, 345)], fill=(235, 85, 25))
        d.rectangle([156, 305, 174, 316], fill=(255, 255, 255))
    else:
        # Clean fresh dark asphalt patch + white reflective lane marking + traffic barrier removed
        d.rectangle([180, 232, 462, 372], fill=(38, 42, 46), outline=(58, 62, 68), width=3)
        for _ in range(320):
            px, py = rng.randint(185, 458), rng.randint(236, 368)
            v = rng.randint(28, 56)
            d.rectangle([px, py, px + 2, py + 2], fill=(v, v, v + 3))
        d.rectangle([308, 175, 330, 222], fill=(242, 244, 248))
        d.rectangle([306, 265, 334, 335], fill=(242, 244, 248))
        d.rectangle([20, 18, 290, 46], fill=(15, 118, 110))
        d.text((30, 26), "REPAIRED PATCH • NANDED PWD", fill=(255, 255, 255))
    return img


def generate_all_samples() -> dict[str, str]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # 1. Citizen Before Photo (Nanded Vazirabad: 19.1385, 77.3212, Dec 28)
    before = _draw_road_base(seed=101, repaired=False)
    p_before = OUT_DIR / "sample_before_pothole.jpg"
    before.save(p_before, format="JPEG", quality=92, exif=_make_exif(19.1385, 77.3212, "2026:12:28 09:15:00"))

    # 2. Sample 1: Plausible Repair After Photo (same Nanded GPS +80m, Dec 29)
    after_ok = _draw_road_base(seed=202, repaired=True)
    p_ok = OUT_DIR / "sample_after_plausible_repair.jpg"
    after_ok.save(p_ok, format="JPEG", quality=92, exif=_make_exif(19.1391, 77.3216, "2026:12:29 14:20:00"))

    # 3. Sample 2: Cropped Copy of Before Photo (Spoof — 78% crop + resized + new EXIF!)
    cropped = before.crop((68, 45, 570, 375)).resize((640, 420), Image.Resampling.LANCZOS)
    p_crop = OUT_DIR / "sample_after_cropped_spoof.jpg"
    cropped.save(p_crop, format="JPEG", quality=88, exif=_make_exif(19.1388, 77.3214, "2026:12:29 14:25:00"))

    # 4. Sample 3: Wrong Location Mismatch (Degloor ~62 km away from Nanded!)
    wrong_loc = _draw_road_base(seed=303, repaired=True)
    p_loc = OUT_DIR / "sample_after_wrong_location.jpg"
    wrong_loc.save(p_loc, format="JPEG", quality=92, exif=_make_exif(18.5494, 77.5758, "2026:12:29 15:00:00"))

    # 5. Sample 4: Missing EXIF + Slightly Blurry Night Shot (Uncertain — ask for retake, NOT cheating!)
    night = Image.new("RGB", (640, 420), (26, 32, 48))
    nd = ImageDraw.Draw(night)
    nd.polygon([(0, 420), (640, 420), (490, 170), (150, 170)], fill=(48, 52, 60))
    nd.rectangle([160, 240, 480, 380], fill=(32, 36, 42))
    nd.ellipse([480, 30, 560, 110], fill=(240, 210, 120))  # warm streetlight glow
    blurry = night.filter(ImageFilter.GaussianBlur(radius=5.0))
    p_unc = OUT_DIR / "sample_after_missing_exif_blurry.jpg"
    blurry.save(p_unc, format="JPEG", quality=85)  # Deliberately zero EXIF!

    return {
        "before": str(p_before),
        "plausible_repair": str(p_ok),
        "cropped_spoof": str(p_crop),
        "wrong_location": str(p_loc),
        "missing_exif_blurry": str(p_unc),
    }


if __name__ == "__main__":
    out = generate_all_samples()
    print("Generated 5 forensic demo photos:", out)
