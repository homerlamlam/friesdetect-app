"""Find separate visible fries via colour-guided SAM prompts. Scores are visual heuristics."""
from functools import lru_cache
from threading import Lock
import math
import os
import uuid

import cv2
import numpy as np
import onnxruntime as ort
from PIL import Image

from setup_models import MODELS

VERSION = "sam2.1-tiny+clip-b32+appearance-v1"
INFERENCE = Lock()
MEAN = np.float32([0.485, 0.456, 0.406])
STD = np.float32([0.229, 0.224, 0.225])
cv2.setNumThreads(2)


@lru_cache(maxsize=3)
def session(name):
    options = ort.SessionOptions()
    options.intra_op_num_threads = max(1, min(6, int(os.getenv("FRIES_THREADS", os.cpu_count() or 2))))
    options.inter_op_num_threads = 1
    if os.getenv("FRIES_LOW_MEMORY") == "1":
        options.enable_cpu_mem_arena = False
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    return ort.InferenceSession(str(MODELS / (name + ".onnx")), sess_options=options,
                                providers=["CPUExecutionProvider"])


def fry_margin(rgb):
    """Compare the image to four fry descriptions and common distractors."""
    data = cv2.resize(rgb, (224, 224), interpolation=cv2.INTER_AREA).astype(np.float32)
    data = ((data / 255 - np.float32([.48145466, .4578275, .40821073]))
            / np.float32([.26862954, .26130258, .27577711]))
    vec = session("clip").run(None, {"pixel_values": data.transpose(2, 0, 1)[None]})[0][0]
    sims = np.load(MODELS / "prompts.npy") @ vec / np.linalg.norm(vec)
    return float(sims[:4].max() - sims[4:].max())


def encoder(rgb):
    enc, dec = session("vision_encoder"), session("prompt_encoder_mask_decoder")
    # This SAM 2 export takes a square resize, without letterboxing.
    img = cv2.resize(rgb, (1024, 1024), interpolation=cv2.INTER_LINEAR)
    img = (np.float32(img) / 255 - MEAN) / STD
    encoded = enc.run(None, {"pixel_values": np.ascontiguousarray(img.transpose(2, 0, 1)[None])})
    args = {key.name: val for key, val in zip(enc.get_outputs(), encoded)}
    args["input_boxes"] = np.zeros((1, 0, 4), dtype=np.float32)
    args["input_labels"] = np.ones((1, 1, 1), dtype=np.int64)
    h, w = rgb.shape[:2]

    def at(x, y):
        args["input_points"] = np.float32([[[[1024 * x / w, 1024 * y / h]]]])
        scores, masks, _ = dec.run(None, args)
        return zip(scores[0, 0], masks[0, 0])

    return at


def photo_array(image: Image.Image):
    small = image.copy()
    small.thumbnail((960, 960), Image.Resampling.LANCZOS)
    return np.asarray(small.convert("RGB"))


def geometry(contour):
    _, dims, _ = cv2.minAreaRect(contour)
    width, length = sorted(dims)
    area = cv2.contourArea(contour)
    hull = cv2.contourArea(cv2.convexHull(contour))
    return width, length, area, area / max(hull, 1)


def seed_weights(rgb):
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    warm = cv2.inRange(hsv, (6, 43, 80), (38, 255, 255))
    strong = cv2.inRange(hsv, (10, 64, 126), (34, 255, 255))
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    smoothed = cv2.GaussianBlur(gray, (7, 7), 1.6)
    edges = cv2.Canny(smoothed, 22, 48)
    inner = cv2.morphologyEx(warm, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    inner[edges > 0] = 0
    dist = cv2.distanceTransform(inner, cv2.DIST_L2, 5)
    # Give priority to centres of long, warm patches. Broad tabletops get low priority.
    scale = max(rgb.shape[:2])
    weights = np.minimum(dist, scale * .036) * np.exp(-np.maximum(dist - scale * .046, 0) / (.035 * scale))
    weights *= (hsv[:, :, 2] / 255) ** 1.6
    weights *= np.where(strong > 0, 1, .38)
    weights[dist < max(1.8, scale * .003)] = 0
    return warm, weights


def segment(rgb):
    h, w = rgb.shape[:2]
    size = max(h, w)
    warm, rest = seed_weights(rgb)
    if not rest.any() or fry_margin(rgb) < -.012:
        return []
    propose = encoder(rgb)
    occupied = np.zeros((h, w), np.uint8)
    contours = []
    # Adaptive sampling skips pixels accounted for by an earlier instance.
    for _ in range(96):
        _, priority, _, xy = cv2.minMaxLoc(rest)
        if priority < size * .00145:
            break
        candidates = []
        ignored = []
        for quality, logits in propose(*xy):
            if quality < .54:
                continue
            mask = (cv2.resize(logits, (w, h)) > 0).astype(np.uint8)
            if not mask[xy[1], xy[0]]:
                continue
            regions, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            c = next((r for r in regions if cv2.pointPolygonTest(r, xy, False) >= 0), None)
            if c is None:
                continue
            width, length, area, solidity = geometry(c)
            if quality > .88 and area < h * w * .45:
                ignored.append((area, c))
            x, y, bw, bh = cv2.boundingRect(c)
            if (x <= 2 or x + bw >= w-2) and (y <= 2 or y + bh >= h-2):
                continue
            if width < size * .008 or length < size * .048 or area < size * size * .00068:
                continue
            if area > h * w * .36 or length / width < 1.62 or length / width > 31:
                continue
            if solidity < .48 or area / (width * length) < .31:
                continue
            # A fry must be a single elongated region, not an entire pile or plate.
            mask.fill(0)
            cv2.drawContours(mask, [c], 0, 255, -1)
            n = cv2.countNonZero(mask)
            color = cv2.countNonZero(cv2.bitwise_and(warm, mask)) / n
            overlap = cv2.countNonZero(cv2.bitwise_and(occupied, mask)) / n
            if color < .58 or overlap > .32:
                continue
            inside = rgb[mask > 0]
            if inside[:, 0].mean() < 125 or inside[:, 1].mean() < 79:
                continue
            if inside[:, 1].std() < 6 and solidity < .88:
                continue
            fitness = float(quality) + .12 * color + .14 * solidity + min(length/width, 5) * .025
            candidates.append((fitness, c, mask, width))
        if candidates:
            _, c, mask, width = max(candidates, key=lambda a: a[0])
            occupied |= mask
            contours.append(c)
            cv2.drawContours(rest, [c], 0, 0, -1)
            cv2.drawContours(rest, [c], 0, 0, int(max(6, width * .29)))
        else:
            cv2.circle(rest, xy, max(5, round(size * .026)), 0, -1)
            if ignored:
                area, c = min(ignored, key=lambda a: a[0])
                if area < h * w * .036 or area > h * w * .23:
                    cv2.drawContours(rest, [c], 0, 0, -1)
    if not contours:
        return []
    # Large regions among otherwise narrow fries are often the bag or tray.
    typical = np.median([geometry(c)[0] for c in contours])
    saturation = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)[:, :, 1]
    min_chroma = min(91, .6 * np.median(saturation[occupied > 0])) if len(contours) >= 6 else 0
    result = []
    for c in contours:
        width, length, area, solidity = geometry(c)
        if len(contours) >= 4 and width > typical * 2.45:
            continue
        x, y, bw, bh = cv2.boundingRect(c)
        # Ignore flat printed colours (e.g., stripes or a logo on the packaging).
        patch = np.zeros((bh, bw), np.uint8)
        cv2.drawContours(patch, [c], 0, 255, -1, offset=(-x, -y))
        core = cv2.erode(patch, np.ones((5, 5), np.uint8), borderValue=0)
        green = rgb[y:y+bh, x:x+bw, 1][core > 0]
        if green.size and np.ptp(np.percentile(green, [25, 75])) < 6:
            continue
        if green.size and np.median(saturation[y:y+bh, x:x+bw][core > 0]) < min_chroma:
            continue
        if (width > typical * 1.65 and len(contours) >= 6 and
                min(x, y, w-x-bw, h-y-bh) < size * .015):
            continue
        if len(contours) < 4 or width > typical * 1.75 or solidity < .58:
            pad = int(min(w, h) * .025)
            roi = rgb[max(y-pad, 0):y+bh+pad, max(x-pad, 0):x+bw+pad]
            if fry_margin(roi) < -.005:
                continue
        result.append(c)
    return result


def limit(t):
    return min(1.0, max(0.0, t))


def describe(rgb, contour, source="sam"):
    h, w = rgb.shape[:2]
    width, length, area, solidity = geometry(contour)
    x, y, bw, bh = cv2.boundingRect(contour)
    crop = rgb[y:y + bh, x:x + bw]
    mask = np.zeros((bh, bw), np.uint8)
    cv2.drawContours(mask, [contour], 0, 255, -1, offset=(-x, -y))
    distance = cv2.distanceTransform(cv2.copyMakeBorder(mask, 1, 1, 1, 1, 0), cv2.DIST_L2, 5)[1:-1, 1:-1]
    core = distance >= max(1, min(width * .07, 5))
    if not np.any(core):
        core = mask > 0
    # Position the score on a real pixel of the fry even for a curved shape.
    yy, xx = np.nonzero(core)
    i = ((xx - xx.mean()) ** 2 + (yy - yy.mean()) ** 2).argmin()
    cx, cy = int(xx[i]) + x, int(yy[i]) + y
    hsv = cv2.cvtColor(crop, cv2.COLOR_RGB2HSV)[core]
    hue, sat, val = np.median(hsv, axis=0)
    gray = cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY).astype(np.float32)
    detail = np.abs(gray - cv2.GaussianBlur(gray, (7, 7), 1.8))[core].mean()
    dark = ((hsv[:, 2] < 129) | ((hsv[:, 0] < 12) & (hsv[:, 2] < 195))).mean()
    # A fixed, interpretable starting preference, never fitted to the user's ratings.
    gold = limit(1 - abs(float(hue) - 18) / 17 - abs(float(sat) - 195) / 235 - abs(float(val) - 228) / 320)
    texture = limit(float(detail) / 7)
    shape = limit(.35 * limit(length / max(width, 1) / 4) + .65 * solidity)
    tones = limit(1 - 2.3 * dark - abs(hsv[:, 2].std() - 23) / 100)
    score = round(100 * (.42 * gold + .24 * texture + .17 * shape + .17 * tones))
    features = dict(hue=hue, saturation=sat, brightness=val, dark_fraction=dark, texture=detail,
                    length=length / max(w,h), width=width / max(w,h), area=area / (w*h),
                    solidity=solidity, gold=gold, tones=tones)
    poly = cv2.approxPolyDP(contour, max(.9, .0014 * cv2.arcLength(contour, True)), True)
    return {
        "id": uuid.uuid4().hex[:12], "source": source, "predicted": score, "rating": None,
        "center": [cx / w, cy / h], "bbox": [x / w, y / h, bw / w, bh / h],
        "polygon": (poly.reshape(-1, 2) / [w, h]).round(6).tolist(),
        "features": {k: round(float(v), 5) for k, v in features.items()},
    }


def analyse(image):
    with INFERENCE:
        rgb = photo_array(image)
        items = [describe(rgb, c) for c in segment(rgb)]
    items.sort(key=lambda f: (round(f["center"][1] * 8), f["center"][0]))
    return [dict(f, number=i) for i, f in enumerate(items, 1)]


def mark(image, a, b):
    """User-specified axis. Store a narrow sampling strip, flagged as manual."""
    rgb = photo_array(image)
    h, w = rgb.shape[:2]
    start, end = np.int32(np.array([a,b]) * [w - 1, h - 1])
    length = math.dist(start, end)
    if length < max(w, h) * .025:
        raise ValueError("两点太近了，请分别点在薯条的两端。")
    mask = np.zeros((h, w), np.uint8)
    cv2.line(mask, start, end, 255, round(max(3, min(length * .105, max(h,w) * .03))))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    return dict(describe(rgb, contours[0], "manual"), axis=[a, b])
