import re
import sys
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup

SITE = "https://www.pornhub.com"
HEADERS = {"User-Agent": "Mozilla/5.0"}
VIDEO_LINK = re.compile(r"(?:^|/)view_video\.php\?viewkey=([a-zA-Z0-9]+)(?:[&#]|$)")
CONTROL_CHARACTERS = re.compile(r"[\x00-\x1f\x7f-\x9f]")


@dataclass(frozen=True)
class Video:
    key: str
    title: str
    thumbnail: str = ""
    duration: str = ""
    channel: str = ""
    views: str = ""


def site_path(href, base=SITE):
    """Keep links from category and pagination markup on the catalogue host."""
    url = urlsplit(urljoin(base, href))
    if url.scheme != "https" or url.netloc != urlsplit(SITE).netloc:
        return ""
    return url.path + ("?" + url.query if url.query else "")


def fetch(path, params=None):
    try:
        response = requests.get(
            SITE + path, params=params, headers=HEADERS, timeout=(5, 12)
        )
    except (requests.Timeout, requests.ConnectionError):
        response = requests.get(
            SITE + path, params=params, headers=HEADERS, timeout=(8, 18)
        )
    response.raise_for_status()
    return response


def category_page(category, page):
    category_id, _, name = category.partition("|")
    if not category_id.isascii() or not category_id.isdigit():
        raise ValueError("Invalid category ID.")

    # Some IDs redirect to search only when page=1 is omitted. Others only
    # exist as links in a particular section's category directory.
    params = {"page": page} if page > 1 else {}
    directories = ["/lesbian/categories", "/categories", "/gay/categories"]
    if name.lower().endswith(" gay"):
        directories.reverse()

    if not name.lower().endswith(" lesbian"):
        try:
            return fetch("/video", {"c": category_id, **params})
        except requests.HTTPError as error:
            if error.response.status_code != 404:
                raise

    for directory in directories:
        try:
            listing = BeautifulSoup(fetch(directory).text, "html.parser")
        except requests.HTTPError as error:
            if error.response.status_code == 404:
                continue
            raise
        link = listing.select_one(f'li[data-category="{category_id}"] a[href]')
        if link:
            path = site_path(link["href"])
            if path:
                return fetch(path, params)
    raise ValueError("This category is unavailable. Try searching by name.")


def clean(text):
    return CONTROL_CHARACTERS.sub(" ", text).strip()


def field(card, selector):
    element = card.select_one(selector)
    return clean(element.get_text(" ", strip=True)) if element else ""


def video_rows(soup, keywords=()):
    results = soup.select_one("#videoCategory, #videoSearchResult")
    if results is not None:
        # A match can come from tags or descriptions as well as the title.
        keywords = ()
    else:
        # Some layouts have no named grid. Exclude navigation and recommendations.
        for section in soup.select("#hottestMenuSection, #bottomVideos"):
            section.decompose()
        results = soup

    seen = set()
    for link in results.find_all("a", href=VIDEO_LINK):
        key = VIDEO_LINK.search(link["href"]).group(1)
        if key in seen:
            continue
        card = link.find_parent("li", class_="videoblock") or link
        image = card.find("img")
        title = clean(link.get("title") or (image and image.get("alt")) or "")
        if not title or (
            keywords and not any(word in title.lower() for word in keywords)
        ):
            continue
        seen.add(key)
        thumbnail = ""
        if image:
            thumbnail = (
                image.get("data-mediumthumb")
                or image.get("data-image")
                or image.get("data-src")
                or image.get("src", "")
            )
        yield Video(
            key,
            title,
            thumbnail,
            field(card, ".duration"),
            field(card, ".usernameWrap a"),
            field(card, ".views"),
        )


def load_page(kind, argument, page=1):
    keywords = ()
    if kind == "category":
        response = category_page(argument, page)
    elif kind == "search":
        keywords = argument.lower().split()
        if not keywords:
            return [], ""
        response = fetch("/video/search", {"search": argument, "page": page})
    elif kind == "next":
        path = site_path(argument)
        if not path:
            raise ValueError("Invalid next page link.")
        response = fetch(path)
    else:
        raise ValueError("Unknown result type.")

    soup = BeautifulSoup(response.text, "html.parser")
    next_link = soup.select_one(
        'link[rel~="next"][href], .page_next a[href], a[rel~="next"][href]'
    )
    next_path = site_path(next_link["href"], response.url) if next_link else ""
    return list(video_rows(soup, keywords)), next_path


def error_message(error):
    if isinstance(error, requests.HTTPError):
        return f"Could not load videos (HTTP {error.response.status_code})."
    if isinstance(error, requests.RequestException):
        return "Could not load videos. Check your connection and try again."
    return str(error)


def print_results(kind, argument, page=1):
    try:
        videos, _ = load_page(kind, argument, page)
    except (requests.RequestException, ValueError) as error:
        print(error_message(error), file=sys.stderr)
        return 1
    for video in videos:
        print(f"{video.key}|{video.title}")
    return 0
