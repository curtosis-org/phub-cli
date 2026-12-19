"""Shared terminal styling and input for the menus and gallery."""

import curses
import os
import unicodedata

ACCENT, TITLE, MUTED, BRAND, PANEL, RULE, ACTIVE, ACTIVE_KEY = range(1, 9)
CLICK = curses.BUTTON1_CLICKED | curses.BUTTON1_PRESSED


def configure():
    curses.curs_set(0)
    curses.mousemask(
        CLICK | curses.BUTTON4_PRESSED | getattr(curses, "BUTTON5_PRESSED", 0)
    )
    curses.mouseinterval(0)
    if hasattr(curses, "set_escdelay"):
        curses.set_escdelay(30)
    if "NO_COLOR" not in os.environ and curses.has_colors() and curses.COLORS >= 256:
        curses.use_default_colors()
        curses.init_pair(ACCENT, 215, -1)
        curses.init_pair(TITLE, 255, -1)
        curses.init_pair(MUTED, 248, -1)
        curses.init_pair(BRAND, 232, 215)
        curses.init_pair(PANEL, 247, 235)
        curses.init_pair(RULE, 239, -1)
        curses.init_pair(ACTIVE, 255, 237)
        curses.init_pair(ACTIVE_KEY, 215, 237)


def truncate(text, limit):
    width = 0
    for i, char in enumerate(text):
        width += 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
        if width > limit:
            return text[: max(0, i - 1)] + "…"
    return text


def put(screen, y, x, text, color=TITLE, width=None, bold=False):
    rows, cols = screen.getmaxyx()
    if not (0 <= y < rows and 0 <= x < cols):
        return
    limit = min(width or cols, cols - x - 1)
    if limit < 1:
        return
    if "NO_COLOR" in os.environ or not curses.has_colors() or curses.COLORS < 256:
        style = curses.A_REVERSE if color in (BRAND, ACTIVE, ACTIVE_KEY) else 0
    else:
        style = curses.color_pair(color)
    if bold:
        style |= curses.A_BOLD
    try:
        screen.addstr(y, x, truncate(text, limit), style)
    except curses.error:
        # A resize or a double-width glyph can move the last cell off-screen.
        pass
