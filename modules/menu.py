"""Full-screen menu. Bash supplies each shortcut and its label."""

import curses
import os
import sys

from screen import (
    ACCENT,
    ACTIVE,
    ACTIVE_KEY,
    BRAND,
    CLICK,
    MUTED,
    RULE,
    TITLE,
    configure,
    put,
)

WORDMARK = (
    "█▀▀▀█  █   █  █   █  █▀▀▀▄",
    "█▄▄▄█  █▄▄▄█  █   █  █▄▄▄▀",
    "█      █   █  █   █  █   █",
    "█      █   █  ▀▄▄▄▀  █▄▄▄▀",
)
CLI = (
    "▄▀▀▀▀  █      ▀▀█▀▀",
    "█      █        █  ",
    "█      █        █  ",
    "▀▄▄▄▄  █▄▄▄▄  ▄▄█▄▄",
)


def draw(screen, title, choices, selected):
    rows, cols = screen.getmaxyx()
    width = min(60, max(1, cols - 6))
    left = max(1, (cols - width) // 2)
    home = title == "phub-cli"
    logo = home and width >= 51 and rows >= 25
    spacing = 3 if rows >= 25 else 2 if rows >= 17 else 1
    height = (8 if logo else 3) + spacing * len(choices) + 3
    top = max(0, (rows - height) // 2)
    screen.erase()
    if logo:
        x = (cols - 52) // 2
        put(screen, top - 1, x + 29, "▄" * 23, ACCENT)
        for line, (word, suffix) in enumerate(zip(WORDMARK, CLI)):
            put(screen, top + line, x, word, TITLE, bold=True)
            put(screen, top + line, x + 29, f"  {suffix}  ", BRAND, bold=True)
        put(screen, top + 4, x + 29, "▀" * 23, ACCENT)
        top += 6
    else:
        put(screen, top, left, " PHUB ", BRAND, bold=True)
        put(screen, top, left + 7, "CLI", TITLE, bold=True)
        if not home:
            put(screen, top, left + 13, title, TITLE, bold=True)
        top += 1
    put(screen, top, left, "─" * width, RULE)
    top += 2
    for i, (key, label) in enumerate(choices):
        y = top + i * spacing
        active = i == selected
        if active:
            put(screen, y, left, " " * width, ACTIVE)
            put(screen, y, left, "▌", ACTIVE_KEY, bold=True)
            put(screen, y, left + width - 4, "→", ACTIVE_KEY, bold=True)
        put(screen, y, left + 3, key, ACTIVE_KEY if active else ACCENT, bold=True)
        put(
            screen,
            y,
            left + 8,
            label,
            ACTIVE if active else TITLE,
            max(1, width - 13),
            active,
        )
    bottom = top + len(choices) * spacing
    put(screen, bottom, left, "─" * width, RULE)
    if width >= 42:
        put(screen, bottom + 2, left, "↑↓  Navigate    Enter  Select", MUTED)
        put(
            screen,
            bottom + 2,
            left + width - 9,
            "Esc  Quit" if home else "Esc  Back",
            MUTED,
        )
    return left, top, width, spacing


def select(screen, title, choices):
    configure()
    selected = 0
    shortcuts = [key.lower() for key, _ in choices]
    while True:
        left, top, width, spacing = draw(screen, title, choices, selected)
        key = screen.get_wch()
        if key == curses.KEY_MOUSE:
            try:
                _, x, y, _, button = curses.getmouse()
            except curses.error:
                continue
            index = (y - top) // spacing
            if (
                button & CLICK
                and left <= x < left + width
                and 0 <= index < len(choices)
                and (y - top) % spacing == 0
            ):
                return shortcuts[index]
            if button & curses.BUTTON4_PRESSED:
                selected = (selected - 1) % len(choices)
            if button & getattr(curses, "BUTTON5_PRESSED", 0):
                selected = (selected + 1) % len(choices)
        elif key in (curses.KEY_UP, "k"):
            selected = (selected - 1) % len(choices)
        elif key in (curses.KEY_DOWN, "j", "\t"):
            selected = (selected + 1) % len(choices)
        elif key in ("\r", "\n", curses.KEY_ENTER):
            return shortcuts[selected]
        elif key == "\x1b":
            if "b" in shortcuts:
                return "b"
            return "2" if title != "phub-cli" else "q"
        elif isinstance(key, str) and key.lower() in shortcuts:
            return key.lower()


if __name__ == "__main__":
    try:
        value = curses.wrapper(
            select, sys.argv[1], list(zip(sys.argv[2::2], sys.argv[3::2]))
        )
        os.write(3, value.encode())
    except KeyboardInterrupt:
        sys.exit(1)
