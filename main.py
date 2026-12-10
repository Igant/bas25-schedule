
import io
import re
import json
import hashlib
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageOps, ImageEnhance, ImageFilter
import pytesseract
from pytesseract import Output

URL = "https://t.me/s/unitech_mo"
HEADERS = {"User-Agent": "Mozilla/5.0"}
MOSCOW = ZoneInfo("Europe/Moscow")
POST_WINDOW_START = (20, 30)
POST_WINDOW_END = (22, 0)


def normalize(text):
    text = text.upper().replace("Ё", "Е")
    return re.sub(r"[^А-ЯA-Z0-9]", "", text)


def get_words(data):
    words = []

    for i, word in enumerate(data["text"]):
        if not word.strip():
            continue

        try:
            confidence = float(data["conf"][i])
        except (ValueError, TypeError):
            confidence = 0

        words.append({
            "text": normalize(word),
            "x": int(data["left"][i]),
            "y": int(data["top"][i]),
            "w": int(data["width"][i]),
            "h": int(data["height"][i]),
            "confidence": confidence
        })

    return words


def find_group(data):
    words = get_words(data)

    for word in words:
        if word["text"] in ("БАС25", "BAC25"):
            if word["confidence"] >= 20:
                return word

    for a in words:
        if a["text"] not in ("БАС", "BAC"):
            continue

        for b in words:
            if b["text"] == "25" and abs(a["y"] - b["y"]) < 50:
                left = min(a["x"], b["x"])
                right = max(a["x"] + a["w"], b["x"] + b["w"])

                return {
                    "text": "БАС25",
                    "x": left,
                    "y": min(a["y"], b["y"]),
                    "w": right - left,
                    "h": max(a["h"], b["h"]),
                    "confidence": min(
                        a["confidence"], b["confidence"]
                    )
                }

    return None


def find_column_bounds(data, group, image_width):
    words = get_words(data)

    group_center = group["x"] + group.get("w", 0) // 2
    group_y = group["y"] + group.get("h", 30) // 2

    # Ищем другие надписи на той же строке,
    # где расположен заголовок БАС-25.
    nearby = []

    for word in words:
        if word["confidence"] < 15:
            continue

        if word["text"] in ("БАС25", "BAC25"):
            continue

        word_y = word["y"] + word["h"] // 2

        if abs(word_y - group_y) > 100:
            continue

        if not re.search(r"[А-ЯA-Z0-9]", word["text"]):
            continue

        center = word["x"] + word["w"] // 2

        if abs(center - group_center) < 100:
            continue

        nearby.append(center)

    left_candidates = [
        x for x in nearby if x < group_center
    ]
    right_candidates = [
        x for x in nearby if x > group_center
    ]

    # Границы — середины между соседними заголовками.
    if left_candidates:
        left = (max(left_candidates) + group_center) // 2
    else:
        left = group_center - int(image_width * 0.12)

    if right_candidates:
        right = (min(right_candidates) + group_center) // 2
    else:
        right = group_center + int(image_width * 0.12)

    left = max(0, left)
    right = min(image_width, right)

    # Защита от слишком узкого столбца.
    if right - left < image_width * 0.08:
        left = max(0, group_center - int(image_width * 0.12))
        right = min(image_width, group_center + int(image_width * 0.12))

    return left, right


def recognize_column(crop):
    best_text = ""
    best_score = -1

    for psm in (6, 11, 4):
        data = pytesseract.image_to_data(
            crop,
            lang="rus+eng",
            config=f"--psm {psm}",
            output_type=Output.DICT
        )

        text = pytesseract.image_to_string(
            crop,
            lang="rus+eng",
            config=f"--psm {psm}"
        )

        score = sum(
            max(0, float(c))
            for c, word in zip(data["conf"], data["text"])
            if word.strip()
        )

        if score > best_score:
            best_score = score
            best_text = text

    return best_text


def recognize_column_words(crop):
    """Return OCR words with coordinates relative to the selected group column."""
    best_data = None
    best_score = -1

    for psm in (6, 11, 4):
        data = pytesseract.image_to_data(
            crop,
            lang="rus+eng",
            config=f"--psm {psm}",
            output_type=Output.DICT
        )

        score = sum(
            max(0, float(conf))
            for conf, word in zip(data["conf"], data["text"])
            if word.strip()
        )

        if score > best_score:
            best_score = score
            best_data = data

    words = []
    if best_data:
        for i, raw in enumerate(best_data["text"]):
            raw = raw.strip()
            if not raw:
                continue
            try:
                confidence = float(best_data["conf"][i])
            except (ValueError, TypeError):
                confidence = 0

            words.append({
                "text": raw,
                "x": int(best_data["left"][i]),
                "y": int(best_data["top"][i]),
                "w": int(best_data["width"][i]),
                "h": int(best_data["height"][i]),
                "confidence": confidence
            })

    return sorted(words, key=lambda item: (item["y"], item["x"]))


def main():
    response = requests.get(URL, headers=HEADERS, timeout=30)
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    candidates = []

    for msg in soup.select(".tgme_widget_message"):
        photo = msg.select_one(".tgme_widget_message_photo_wrap")
        time_el = msg.select_one("time")

        if not photo or not time_el or not time_el.get("datetime"):
            continue

        match = re.search(
            r"""url\(['"]?(.*?)['"]?\)""",
            photo.get("style", "")
        )
        if not match:
            continue

        try:
            published_utc = datetime.fromisoformat(
                time_el["datetime"].replace("Z", "+00:00")
            )
            published_moscow = published_utc.astimezone(MOSCOW)
        except (ValueError, TypeError):
            continue

        minutes = published_moscow.hour * 60 + published_moscow.minute
        start_minutes = POST_WINDOW_START[0] * 60 + POST_WINDOW_START[1]
        end_minutes = POST_WINDOW_END[0] * 60 + POST_WINDOW_END[1]

        if not (start_minutes <= minutes <= end_minutes):
            continue

        link_el = msg.select_one(".tgme_widget_message_date")
        candidates.append({
            "photo_url": urljoin(URL, match.group(1)),
            "published_at": published_utc.isoformat(),
            "published_moscow": published_moscow.isoformat(),
            "schedule_for": (published_moscow.date() + timedelta(days=1)).isoformat(),
            "post_url": urljoin(URL, link_el.get("href")) if link_el else URL,
            "_sort": published_utc
        })

    if not candidates:
        raise RuntimeError(
            "No timetable photo found in the 20:30-22:00 Moscow posting window"
        )

    found = max(candidates, key=lambda item: item["_sort"])
    found.pop("_sort", None)

    image_response = requests.get(
        found["photo_url"], headers=HEADERS, timeout=45
    )
    image_response.raise_for_status()

    raw = image_response.content
    original = Image.open(io.BytesIO(raw)).convert("RGB")

    Path("debug").mkdir(exist_ok=True)
    original.save("debug/source.jpg", quality=95)

    enlarged = original.resize(
        (original.width * 4, original.height * 4),
        Image.Resampling.LANCZOS
    )

    gray = ImageOps.grayscale(enlarged)
    gray = ImageOps.autocontrast(gray)
    gray = ImageEnhance.Contrast(gray).enhance(1.5)
    gray = gray.filter(ImageFilter.SHARPEN)

    best_text = ""
    best_data = None
    best_score = -1

    for psm in (6, 11, 12):
        data = pytesseract.image_to_data(
            gray,
            lang="rus+eng",
            config=f"--psm {psm}",
            output_type=Output.DICT
        )

        text = pytesseract.image_to_string(
            gray, lang="rus+eng", config=f"--psm {psm}"
        )

        score = sum(
            max(0, float(c))
            for c, word in zip(data["conf"], data["text"])
            if word.strip()
        )

        if score > best_score:
            best_score = score
            best_text = text
            best_data = data


    group = find_group(best_data) if best_data else None

    group_candidates = []

    if best_data:
        for word in get_words(best_data):
            if re.search(r"[А-ЯA-Z]{1,5}\d{1,2}", word["text"]):
                if word["confidence"] >= 15:
                    group_candidates.append(word)

    column_text = ""
    column_words = []
    column_bounds = None

    if group:
        left, right = find_column_bounds(
            best_data, group, gray.width
        )

        column_bounds = {
            "left": left,
            "right": right,
            "width": right - left
        }

        crop = gray.crop((left, 0, right, gray.height))
        crop.save("debug/bas25_column.png")
        column_text = recognize_column(crop)
        column_words = recognize_column_words(crop)

    gray.save("debug/processed.png")

    payload = {
        "group_candidates": group_candidates,
        "group": "БАС-25",
        "source": URL,
        "photo_url": found["photo_url"],
        "post_url": found["post_url"],
        "published_at": found["published_at"],
        "published_moscow": found["published_moscow"],
        "schedule_for": found["schedule_for"],
        "posting_window_moscow": "20:30-22:00",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "image_sha256": hashlib.sha256(raw).hexdigest(),
        "image_size": list(original.size),
        "processed_size": list(gray.size),
        "group_detected": group is not None,
        "group_coordinates": group,
        "column_bounds": column_bounds,
        "ocr_text": best_text,
        "column_ocr": column_text,
        "column_words": column_words,
        "lessons": [],
        "status": "ocr_column_coordinates_ready" if column_words else "ocr_diagnostic_only"
    }

    Path("schedule.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("Group detected:", group is not None)
    print("Column bounds:", column_bounds)
    print("Image size:", original.size)


if __name__ == "__main__":
    main()

