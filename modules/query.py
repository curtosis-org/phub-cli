"""Search with session history and on-demand web suggestions."""

import curses
import os
import queue
import sys
import threading

import requests
from bs4 import BeautifulSoup
from results import HEADERS, SITE, clean
from screen import ACCENT, ACTIVE, BRAND, CLICK, MUTED, RULE, TITLE, configure, put


def suggestions(query):
    with requests.Session() as session:
        session.headers.update(HEADERS)
        home = session.get(SITE + "/", timeout=8)
        home.raise_for_status()
        field = BeautifulSoup(home.text, "html.parser").select_one(
            "#searchInput[data-token]"
        )
        if not field:
            return []
        response = session.get(
            SITE + "/api/v1/video/search_autocomplete",
            params={
                "q": query,
                "token": field["data-token"],
                "alt": 0,
                "pornstars": "true",
                "orientation": field.get("data-orientation", "straight"),
            },
            headers={"X-Requested-With": "XMLHttpRequest", "Referer": SITE + "/"},
            timeout=8,
        )
        response.raise_for_status()
        data = response.json()
        values = data.get("queries") if isinstance(data, dict) else None
        if not isinstance(values, list):
            return []
        return [
            clean(value) for value in values if isinstance(value, str) and value.strip()
        ]


def lookup(query, replies):
    try:
        replies.put((query, suggestions(query)))
    except (requests.RequestException, ValueError):
        replies.put((query, None))


def search(screen, history):
    configure()
    screen.timeout(100)
    replies = queue.SimpleQueue()
    pending = False
    typed = ""
    choices = history
    selected = -1
    caption = "Recent searches" if history else ""

    while True:
        if not replies.empty():
            sent, matches = replies.get()
            pending = False
            if sent == typed:
                selected = -1
                choices = matches or []
                caption = "Suggestions" if choices else "No suggestions"
                if matches is None:
                    caption = "Suggestions unavailable. Enter still searches."

        rows, cols = screen.getmaxyx()
        width = min(68, max(1, cols - 6))
        left = (cols - width) // 2
        top = max(0, (rows - 20) // 2)
        visible = choices[: max(0, min(10, rows - top - 9))]
        selected = min(selected, len(visible) - 1)
        screen.erase()
        put(screen, top, left, " PHUB ", BRAND, bold=True)
        put(screen, top, left + 7, "CLI   ╱   Search videos", TITLE, bold=True)
        put(screen, top + 1, left, "─" * width, RULE)
        query = typed[-max(1, width - 5) :]
        put(
            screen,
            top + 3,
            left,
            "❯ " + query + ("▏" if selected < 0 else ""),
            ACCENT,
            width,
        )
        put(screen, top + 5, left, "─" * width, RULE)
        put(
            screen,
            top + 6,
            left,
            "Finding suggestions…" if pending else caption,
            MUTED,
            width,
        )
        for i, choice in enumerate(visible):
            put(
                screen,
                top + 7 + i,
                left,
                ("  " + choice).ljust(width),
                ACTIVE if i == selected else TITLE,
                width,
            )
        put(
            screen,
            min(rows - 1, top + 19),
            left,
            "Enter  Search    Tab  Web suggestions    Esc  Back",
            MUTED,
            width,
        )
        try:
            key = screen.get_wch()
        except curses.error:
            continue
        if key == "\x1b":
            return ""
        if key in ("\r", "\n", curses.KEY_ENTER):
            return choices[selected] if selected >= 0 else typed.strip()
        if key == curses.KEY_MOUSE:
            try:
                _, x, y, _, button = curses.getmouse()
            except curses.error:
                continue
            index = y - top - 7
            if (
                button & CLICK
                and left <= x < left + width
                and 0 <= index < len(visible)
            ):
                return visible[index]
        elif key == curses.KEY_UP:
            selected = max(-1, selected - 1)
        elif key == curses.KEY_DOWN:
            selected = min(len(visible) - 1, selected + 1)
        elif key == "\t" and typed.strip() and not pending:
            pending = True
            threading.Thread(target=lookup, args=(typed, replies), daemon=True).start()
        elif (
            key in ("\x7f", "\b", curses.KEY_BACKSPACE)
            or isinstance(key, str)
            and key.isprintable()
        ):
            typed = (
                typed[:-1]
                if key in ("\x7f", "\b", curses.KEY_BACKSPACE)
                else (typed + key)[:150]
            )
            choices = [
                value for value in history if typed.casefold() in value.casefold()
            ]
            caption = "Recent searches" if choices else ""
            selected = -1


if __name__ == "__main__":
    try:
        value = curses.wrapper(search, [clean(item) for item in sys.argv[1:]])
        os.write(3, value.encode())
    except KeyboardInterrupt:
        sys.exit(1)
