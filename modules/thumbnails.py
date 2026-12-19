"""Load public preview images in memory and draw them with Kitty graphics."""

import base64
import io
import queue
import re
import sys
import threading
from collections import OrderedDict
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup
from PIL import Image, ImageOps
from results import HEADERS, SITE

IMAGE_HEADERS = {
    **HEADERS,
    "Referer": SITE + "/",
    "Accept": "image/webp,image/jpeg,image/png",
}
MAX_BYTES = 4 * 1024 * 1024
COVER_TAG = re.compile(
    rb"""<meta\b[^>]*\bproperty\s*=\s*["']og:image["'][^>]*>""", re.IGNORECASE
)


def cover_url(key):
    # The listing contains a small still. The page advertises a larger version
    # in its Open Graph metadata, before the player or any media content.
    with requests.get(
        SITE + "/view_video.php",
        params={"viewkey": key},
        headers=HEADERS,
        stream=True,
        timeout=(4, 6),
    ) as response:
        response.raise_for_status()
        head = bytearray()
        for block in response.iter_content(16384):
            head.extend(block)
            if COVER_TAG.search(head) or b"</head>" in head or len(head) >= 256 * 1024:
                break
    meta = BeautifulSoup(bytes(head), "html.parser").select_one(
        'meta[property="og:image"]'
    )
    return meta.get("content", "") if meta else ""


def get_image(url):
    if not url:
        return None
    url = urljoin(SITE, url)
    parsed = urlsplit(url)
    host = parsed.hostname or ""
    if parsed.scheme != "https" or not host.endswith((".phncdn.com", ".pornhub.com")):
        return None

    with requests.get(
        url,
        headers=IMAGE_HEADERS,
        stream=True,
        timeout=(4, 6),
        allow_redirects=False,
    ) as response:
        response.raise_for_status()
        if not response.headers.get("Content-Type", "").startswith("image/"):
            return None
        data = io.BytesIO()
        for block in response.iter_content(65536):
            if data.tell() + len(block) > MAX_BYTES:
                return None
            data.write(block)

    with Image.open(data) as image:
        if image.width * image.height > 8_000_000 or image.width < 48:
            return None
        image.thumbnail((1280, 720), Image.Resampling.LANCZOS)
        return image.convert("RGB")


class Thumbnails:
    """Only schedule visible tiles. A slow CDN must never hold up a keypress."""

    def __init__(self):
        self.images = OrderedDict()
        self.pending = set()
        self.completed = queue.SimpleQueue()

    def _load(self, video, large):
        image = None
        try:
            url = "" if large else video.thumbnail
            for _ in range(2):
                try:
                    if large and not url:
                        url = cover_url(video.key)
                    image = get_image(url)
                    break
                except (requests.Timeout, requests.ConnectionError):
                    continue
        except (OSError, ValueError, Image.DecompressionBombError):
            pass
        finally:
            self.completed.put(((video.key, large), image))

    def request(self, video, large=False):
        key = (video.key, large)
        if key in self.images:
            self.images.move_to_end(key)
        elif key not in self.pending and len(self.pending) < 4:
            self.pending.add(key)
            threading.Thread(
                target=self._load, args=(video, large), daemon=True
            ).start()

    def collect(self):
        changed = False
        while not self.completed.empty():
            key, image = self.completed.get()
            self.pending.remove(key)
            self.images[key] = image
            if len(self.images) > 40:
                self.images.popitem(last=False)
            changed = True
        return changed

    def best(self, key):
        preview = self.images.get((key, False))
        cover = self.images.get((key, True))
        if not cover or (
            preview and preview.width * preview.height >= cover.width * cover.height
        ):
            return preview
        return cover


def graphic(command, payload=""):
    return f"\033_G{command},q=2;{payload}\033\\"


def display(image, image_id, col, row, width, height, cell):
    """Send an aspect-correct RGB image in Kitty's 4096-byte base64 chunks."""
    pixels = (round(width * cell[0]), round(height * cell[1]))
    tile = ImageOps.fit(image, pixels, method=Image.Resampling.LANCZOS)
    data = base64.b64encode(tile.tobytes()).decode("ascii")
    prefix = f"a=T,i={image_id},f=24,s={tile.width},v={tile.height},c={width},r={height},C=1,"
    output = [f"\033[{row + 1};{col + 1}H"]
    for start in range(0, len(data), 4096):
        more = int(start + 4096 < len(data))
        output.append(graphic(f"{prefix}m={more}", data[start : start + 4096]))
        prefix = ""
    sys.stdout.write("".join(output))
