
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
    text = re.sub(r"[^А-ЯA-Z0-9]", "", text)
    return text

def find_group(data):
    words = [
        (i, normalize(word), int(data["left"][i]),
         int(data["top"][i]), int(data["width"][i]),
         int(data["height"][i]))
        for i, word in enumerate(data["text"])
        if word.strip()
    ]

    # Ищем БАС-25 как одним словом или двумя соседними
    for i, word, x, y, w, h in words:
        if re.fullmatch(r"БАС25|BAC25", word):
            return {"x": x + w // 2, "y": y, "confidence": data["conf"][i]}

    for i in range(len(words) - 1):
        a = words[i]
        b = words[i + 1]

        if a[1] in ("БАС", "BAC") and b[1] == "25":
            if abs(a[3] - b[3]) < max(a[5], b[5]) * 2:
                return {
                    "x": (a[2] + b[2] + b[4]) // 2,
                    "y": min(a[3], b[3]),
                    "confidence": min(
                        float(data["conf"][a[0]]),
                        float(data["conf"][b[0]])
                    )
                }
    return None

def main():
    page = requests.get(URL, headers=HEADERS, timeout=30)
    page.raise_for_status()
    soup = BeautifulSoup(page.text, "html.parser")

    found = None

    for msg in reversed(soup.select(".tgme_widget_message")):
        photo = msg.select_one(".tgme_widget_message_photo_wrap")
        if not photo:
            continue

        match = re.search(r"""url\(['"]?(.*?)['"]?\)""",
                          photo.get("style", ""))
        if not match:
            continue

        time_el = msg.select_one("time")
        link_el = msg.select_one(".tgme_widget_message_date")

        found = (
            urljoin(URL, match.group(1)),
            time_el.get("datetime") if time_el else None,
            urljoin(URL, link_el.get("href")) if link_el else URL
        )
        break

    if not found:
        raise RuntimeError("Telegram photo not found")

    image_url, published, post_url = found

    response = requests.get(image_url, headers=HEADERS, timeout=45)
    response.raise_for_status()

    original = Image.open(io.BytesIO(response.content)).convert("RGB")

    # Увеличиваем фотографию и улучшаем контраст
    image = original.resize(
        (original.width * 3, original.height * 3),
        Image.Resampling.LANCZOS
    )
    image = ImageOps.grayscale(image)
    image = ImageOps.autocontrast(image)
    image = ImageEnhance.Contrast(image).enhance(1.7)
    image = image.filter(ImageFilter.SHARPEN)

    # Несколько вариантов распознавания
    text1 = pytesseract.image_to_string(
        image, lang="rus+eng", config="--psm 6"
    )
    text2 = pytesseract.image_to_string(
        image, lang="rus+eng", config="--psm 11"
    )

    # Координаты слов для поиска заголовка группы
    data = pytesseract.image_to_data(
        image,
        lang="rus+eng",
        config="--psm 11",
        output_type=Output.DICT
    )

    group = find_group(data)

    column_text = ""
    if group:
        center = group["x"]
        width = image.width
        # Предварительная область вокруг найденного заголовка.
        # Ширину колонки пока нужно проверить на реальных таблицах.
        left = max(0, center - int(width * 0.09))
        right = min(width, center + int(width * 0.09))
        crop = image.crop((left, group["y"], right, image.height))
        column_text = pytesseract.image_to_string(
            crop, lang="rus+eng", config="--psm 6"
        )

    payload = {
        "group": "БАС-25",
        "source": URL,
        "post_url": post_url,
        "published_at": published,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "image_sha256": hashlib.sha256(response.content).hexdigest(),
        "image_size": list(original.size),
        "processed_size": list(image.size),
        "group_detected": group is not None,
        "group_coordinates": group,
        "ocr_text": text1,
        "ocr_text_alternative": text2,
        "column_ocr": column_text,
        "lessons": [],
        "status": (
            "group_column_candidate_found"
            if group else "group_header_not_detected"
        )
    }

    Path("schedule.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    print("BAS-25 detected:", group is not None)

if __name__ == "__main__":
    main()
