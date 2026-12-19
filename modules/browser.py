"""Page through listings, keeping previously visited pages in this session."""

import os
import subprocess
import sys
from functools import partial
from pathlib import Path

import requests
from results import clean, error_message, load_page

PLAYER = Path(__file__).with_name("player.sh")


def text_picker(videos, label, page, has_next, options):
    rows = [f"{video.key}|{video.title}" for video in videos]
    if page > 1:
        rows.append("PREV|← Previous page")
    if has_next:
        rows.append("NEXT|Next page →")
    command = [
        "fzf",
        *options,
        f"--prompt={label} (page {page}) ❯ ",
        "--delimiter=|",
        "--with-nth=2..",
        '--preview=printf "%s\\n" {} | cut -d"|" -f2-',
        "--preview-window=down:3:wrap",
    ]
    selection = subprocess.run(
        command,
        input="\n".join(rows),
        stdout=subprocess.PIPE,
        text=True,
        check=False,
    )
    return selection.stdout.partition("|")[0], ""


def get_gallery():
    if os.environ.get("PHUBCLI_THUMBNAILS") == "0" or not sys.stdout.isatty():
        return None
    if not (
        os.environ.get("KITTY_WINDOW_ID") or os.environ.get("TERM") == "xterm-kitty"
    ):
        return None
    try:
        from gallery import Gallery
    except ImportError:
        return None
    return Gallery()


def browse(label, kind, argument, *options):
    gallery = get_gallery()
    if gallery and kind == "search":
        label = f"Search  /  {clean(argument)}"
    pages = []
    index = 0
    while True:
        if index == len(pages):
            status = f"Loading {label} · Page {index + 1}…"
            try:
                if gallery:
                    videos, next_path = gallery.loading(
                        status, partial(load_page, kind, argument)
                    )
                else:
                    print(status, flush=True)
                    videos, next_path = load_page(kind, argument)
                if not videos:
                    raise ValueError("No videos found on this page.")
            except (requests.RequestException, ValueError) as error:
                print(error_message(error), file=sys.stderr)
                input("Press Enter to return… ")
                if not pages:
                    return 0
                index -= 1
                continue
            pages.append((videos, next_path))

        videos, next_path = pages[index]
        if gallery:
            key, action = gallery.pick(videos, label, index + 1, bool(next_path))
        else:
            key, action = text_picker(
                videos, label, index + 1, bool(next_path), options
            )
        if not key:
            return 0
        if key == "NEXT" and next_path:
            index += 1
            kind, argument = "next", next_path
        elif key == "PREV" and index:
            index -= 1
        else:
            result = subprocess.run(["bash", PLAYER, key, action], check=False)
            if result.returncode:
                # The action menu distinguishes Home from Quit.
                return 10 if result.returncode == 10 else 0


if __name__ == "__main__":
    try:
        sys.exit(browse(*sys.argv[1:]))
    except (KeyboardInterrupt, EOFError):
        sys.exit(0)
