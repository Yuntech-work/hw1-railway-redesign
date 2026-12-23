# -*- coding: utf-8 -*-
"""Create retouched report copies (remove browser-extension translate badge).
Originals in assets/final/before and assets/final/after-local stay untouched.
Copies go to assets/final/report-clean/ with the same relative layout.
"""
from pathlib import Path
import shutil
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "assets" / "final"
DST = SRC / "report-clean"


def load(path):
    return np.array(Image.open(path).convert("RGB")).astype(np.int32)


def save(arr, path):
    Image.fromarray(arr.astype(np.uint8), "RGB").save(path)


def desktop_model(y, x, corner_axis=None, corner_rows=None):
    if corner_axis is not None and corner_rows and corner_rows[0] <= y <= corner_rows[1] and x <= 1077:
        return None  # signal: mirror from left side
    if x <= 1076:
        return (255, 255, 255)
    if x == 1077:
        return (203, 213, 225)
    if x == 1078:
        return (243, 245, 248)
    if x == 1079:
        return (247, 249, 251)
    if x <= 1103:
        return (248, 250, 252)
    return (243, 246, 250)


def compute_desktop_mask(base):
    """Exact overlay mask from the pure-white card image, then pad 1px."""
    spans = {}
    for y in range(340, 430):
        xs = []
        for x in range(1040, 1130):
            if tuple(base[y, x]) != desktop_model(y, x):
                xs.append(x)
        if xs:
            spans[y] = (min(xs) - 1, max(xs) + 1)
    return spans


def apply_span_mask(img, spans):
    out = img.copy()
    for y, (x0, x1) in spans.items():
        out[y, x0:x1 + 1] = 0  # marker
    return out


def retouch_desktop(path, spans, corner=None):
    img = load(path)
    out = img.copy()
    h, w, _ = img.shape
    for y, (x0, x1) in spans.items():
        for x in range(x0, min(x1, w - 1) + 1):
            if x < 1040:
                continue
            src = img[y, 1103 - x] if (corner and corner[0] <= y <= corner[1] and x <= 1077) else None
            if src is not None:
                rgb = src
            else:
                rgb = desktop_model(y, x)
            out[y, x] = rgb
    save(out, path)
    return out


def retouch_before(path):
    img = load(path)
    out = img.copy()
    out[320:386, 1210:1265] = (248, 250, 252)
    save(out, path)
    return out


def retouch_mobile_search(path, spans):
    img = load(path)
    out = img.copy()
    for y, (x0, x1) in spans.items():
        for x in range(x0, x1 + 1):
            out[y, x] = (248, 250, 252)
    save(out, path)
    return out


def retouch_mobile_results(path, spans):
    img = load(path)
    out = img.copy()
    clean_row = img[400]
    BLUE = (11, 79, 143)
    BG = (248, 250, 252)
    for y, (x0, x1) in spans.items():
        for x in range(x0, x1 + 1):
            if y <= 366:
                rgb = img[y, 389 - x]
            elif x <= 373:
                rgb = BLUE
            else:
                rgb = clean_row[x]
            out[y, x] = rgb
    save(out, path)
    return out


def retouch_tablet(path):
    img = load(path)
    out = img.copy()
    for y in range(359, 418):
        for x in range(776, 820):
            out[y, x] = img[y, 819 - x]
        # x=775 crosses the rounded right edge of the orange button at y=362..364;
        # those antialiased button pixels are not part of the badge and stay.
        for y2 in range(362, 365):
            out[y2, 775] = img[y2, 775]
    save(out, path)
    return out


def main():
    used = {
        "before": {"01-search-large.png", "02-search-default.png", "04-results-filter-zero.png",
                   "05-compare-recommend-soldout.png", "07-fares-empty.png", "08-home-default.png"},
        "after-local": {"01-home.png", "02-search.png", "06-fares-empty.png", "07-search-large.png",
                        "08-compare.png", "10-results-empty-filters.png", "12-mobile-results.png",
                        "15-mobile-search.png", "17-tablet-results.png"},
    }
    if DST.exists():
        shutil.rmtree(DST)
    for sub, names in used.items():
        (DST / sub).mkdir(parents=True, exist_ok=True)
        for name in names:
            shutil.copy2(SRC / sub / name, DST / sub / name)
    base = load(DST / "after-local" / "10-results-empty-filters.png")
    spans = compute_desktop_mask(base)
    print("desktop mask rows:", min(spans), max(spans), "pixels:", sum(x1 - x0 + 1 for x0, x1 in spans.values()))
    for f, corner in [("02-search.png", (350, 364)), ("06-fares-empty.png", (350, 364)), ("07-search-large.png", None), ("10-results-empty-filters.png", None)]:
        retouch_desktop(DST / "after-local" / f, spans, corner)
        print("done", f)
    # Divider / structural horizontal lines that run to the card right border:
    # 02-search has a full-width divider at y=413, 07-search-large at y=407.
    for f, dy in (("02-search.png", 413), ("07-search-large.png", 407)):
        img = load(DST / "after-local" / f)
        out = img.copy()
        for x in range(1040, 1078):
            out[dy, x] = (203, 213, 225)
        save(out, DST / "after-local" / f)
        print("restored divider", f, dy)
    # 08-compare has its own model (inner table border x1049, outer border x1077)
    img = load(DST / "after-local" / "08-compare.png")
    out = img.copy()
    for y, (x0, x1) in spans.items():
        for x in range(max(x0, 1040), x1 + 1):
            if x < 1049:
                continue
            if x == 1049:
                rgb = (203, 213, 225)
            elif x <= 1076:
                rgb = (255, 255, 255)
            elif x == 1077:
                rgb = (203, 213, 225)
            elif x == 1078:
                rgb = (243, 245, 248)
            elif x == 1079:
                rgb = (247, 249, 251)
            elif x <= 1103:
                rgb = (248, 250, 252)
            else:
                rgb = (243, 246, 250)
            out[y, x] = rgb
    save(out, DST / "after-local" / "08-compare.png")
    print("done 08-compare.png")
    # 01-home already uses desktop model? its background/model differs -> redo
    img = load(SRC / "after-local" / "01-home.png")
    out = img.copy()
    for y, (x0, x1) in spans.items():
        for x in range(max(x0, 1040), x1 + 1):
            if x <= 1077:
                rgb = img[805 - y, x] if y <= 363 else (230, 239, 248)
            elif x <= 1103:
                rgb = (248, 250, 252)
            else:
                rgb = (243, 246, 250)
            out[y, x] = rgb
    save(out, DST / "after-local" / "01-home.png")
    print("done 01-home.png")
    # Before (overlay over plain page background)
    for f in ("01-search-large.png", "07-fares-empty.png", "08-home-default.png"):
        retouch_before(DST / "before" / f)
        print("done before", f)
    # Mobile: exact overlay mask from 15-mobile-search (pure background)
    img15 = load(SRC / "after-local" / "15-mobile-search.png")
    spans_m = {}
    for y in range(320, 400):
        xs = [x for x in range(320, 390) if tuple(img15[y, x]) != (248, 250, 252)]
        if xs:
            spans_m[y] = (max(0, min(xs) - 1), min(389, max(xs) + 1))
    print("mobile mask rows:", min(spans_m), max(spans_m))
    retouch_mobile_search(DST / "after-local" / "15-mobile-search.png", spans_m)
    retouch_mobile_results(DST / "after-local" / "12-mobile-results.png", spans_m)
    retouch_tablet(DST / "after-local" / "17-tablet-results.png")
    print("done mobile/tablet")
    print("output dir:", DST)


if __name__ == "__main__":
    main()
