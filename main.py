
import io
import re
import json
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageOps, ImageEnhance, ImageFilter
import pytesseract
from pytesseract import Output

URL = "https://t.me/s/unitech_mo"
HEADERS = {"User-Agent": "Mozilla/5.0"}

def normalize(text):
    text = text.upper().replace("Ё", "Е")
    return re.sub(r"[^А-ЯA-Z0-9]", "", text)

def find_group(data):
    words = []
    for i, word in enumerate(data["text"]):
        if not word.strip():
            continue
        words.append({
            "text": normalize(word),
            "x": int(data["left"][i]),
            "y": int(data["top"][i]),
            "w": int(data["width"][i]),
            "h": int(data["height"][i]),
            "confidence": float(data["conf"][i])
        })

    for word in words:
        if word["text"] in ("БАС25", "BAC25"):
            if word["confidence"] >= 20:
                return word

    for a in words:
        if a["text"] not in ("БАС", "BAC"):
            continue
        for b in words:
            if b["text"] == "25" and abs(a["y"] - b["y"]) < 50:
                return {
                    "x": (a["x"] + b["x"] + b["w"]) // 2,
                    "y": min(a["y"], b["y"]),
                    "confidence": min(a["confidence"], b["confidence"])
                }
    return None

def main():
    old = {}
    if Path("schedule.json").exists():
        try:
            old = json.loads(Path("schedule.json").read_text(encoding="utf-8"))
        except Exception:
            pass

    response = requests.get(URL, headers=HEADERS, timeout=30)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    found = None
    for msg in reversed(soup.select(".tgme_widget_message")):
        photo = msg.select_one(".tgme_widget_message_photo_wrap")
        if not photo:
            continue

        match = re.search(
            r"""url\(['"]?(.*?)['"]?\)""",
            photo.get("style", "")
        )
        if not match:
            continue

        time_el = msg.select_one("time")
        link_el = msg.select_one(".tgme_widget_message_date")

        found = {
            "photo_url": urljoin(URL, match.group(1)),
            "published_at": time_el.get("datetime") if time_el else None,
            "post_url": urljoin(URL, link_el.get("href")) if link_el else URL
        }
        break

    if not found:
        raise RuntimeError("Telegram photo not found")

    image_response = requests.get(
        found["photo_url"], headers=HEADERS, timeout=45
    )
    image_response.raise_for_status()

    raw = image_response.content
    original = Image.open(io.BytesIO(raw)).convert("RGB")

    # Несколько вариантов обработки изображения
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
    column_text = ""

    if group:
        center = group["x"] + group.get("w", 0) // 2
        # Сохраняем широкую диагностическую область.
        left = max(0, center - int(gray.width * 0.12))
        right = min(gray.width, center + int(gray.width * 0.12))
        crop = gray.crop((left, group["y"], right, gray.height))
        column_text = pytesseract.image_to_string(
            crop, lang="rus+eng", config="--psm 6"
        )

    payload = {
        "group": "БАС-25",
        "source": URL,
        "photo_url": found["photo_url"],
        "post_url": found["post_url"],
        "published_at": found["published_at"],
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "image_sha256": hashlib.sha256(raw).hexdigest(),
        "image_size": list(original.size),
        "processed_size": list(gray.size),
        "group_detected": group is not None,
        "group_coordinates": group,
        "ocr_text": best_text,
        "column_ocr": column_text,
        "lessons": [],
        "status": "ocr_diagnostic_only"
    }

    Path("schedule.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    print("Group detected:", group is not None)
    print("Image size:", original.size)

if __name__ == "__main__":
    main()
