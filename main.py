import io, re, json, hashlib
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
from PIL import Image
import pytesseract

URL = "https://t.me/s/unitech_mo"
headers = {"User-Agent": "Mozilla/5.0"}

def main():
    page = requests.get(URL, headers=headers, timeout=30)
    page.raise_for_status()
    soup = BeautifulSoup(page.text, "html.parser")
    found = None
    for msg in reversed(soup.select(".tgme_widget_message")):
        photo = msg.select_one(".tgme_widget_message_photo_wrap")
        if not photo:
            continue
        m = re.search(r"""url\(['"]?(.*?)['"]?\)""", photo.get("style", ""))
        if not m:
            continue
        time_el = msg.select_one("time")
        link_el = msg.select_one(".tgme_widget_message_date")
        found = (urljoin(URL, m.group(1)),
                 time_el.get("datetime") if time_el else None,
                 urljoin(URL, link_el.get("href")) if link_el else URL)
        break
    if not found:
        raise RuntimeError("No photo post found in public Telegram preview.")
    image_url, published, post_url = found
    response = requests.get(image_url, headers=headers, timeout=45)
    response.raise_for_status()
    image = Image.open(io.BytesIO(response.content)).convert("RGB")
    text = pytesseract.image_to_string(image, lang="rus+eng", config="--psm 6")
    payload = {
        "group": "БАС-25",
        "source": URL,
        "post_url": post_url,
        "published_at": published,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "image_sha256": hashlib.sha256(response.content).hexdigest(),
        "image_size": list(image.size),
        "group_detected": bool(re.search(r"БАС[\s\-–]?25", text, re.I)),
        "ocr_text": text,
        "lessons": [],
        "status": "ocr_diagnostic_only"
    }
    Path("schedule.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print("OCR diagnostic saved; BAS-25 detected:", payload["group_detected"])

if __name__ == "__main__":
    main()
