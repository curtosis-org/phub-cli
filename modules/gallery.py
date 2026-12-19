"""Keyboard and mouse thumbnail browser for terminals with Kitty graphics."""

import curses
import fcntl
import os
import struct
import sys
import termios
import threading
import time
from concurrent.futures import Future

from screen import ACCENT, BRAND, CLICK, MUTED, PANEL, RULE, TITLE, configure, put
from thumbnails import Thumbnails, display, graphic


def cell_size():
    rows, cols, width, height = struct.unpack(
        "HHHH", fcntl.ioctl(sys.stdout, termios.TIOCGWINSZ, bytes(8))
    )
    if not all((rows, cols, width, height)):
        return 9, 18
    return width / cols, height / rows


def layout(cols, rows, cell, enlarged):
    columns = 1 if enlarged else min(4, max(1, (cols - 2) // 38))
    available = max(8, rows - 7)
    ratio = (cell[0] / cell[1]) * 9 / 16
    width = max(1, min((cols - 3) // columns - 3, int((available - 5) / ratio)))
    height = max(2, round(width * ratio))
    lines = max(1, available // (height + 5))
    left = (cols - columns * (width + 3) + 3) // 2
    return columns, lines, width, height, left


class Gallery:
    def __init__(self):
        self.thumbs = Thumbnails()
        self.page = None
        self.focus = 0
        self.query = ""
        self.enlarged = False
        self.images = {}
        self.targets = []

    @staticmethod
    def loading(label, load):
        return curses.wrapper(Gallery._wait, label, load)

    @staticmethod
    def _wait(screen, label, load):
        configure()
        screen.timeout(100)
        result = Future()

        def fetch():
            try:
                result.set_result(load())
            except Exception as error:  # noqa: BLE001 - re-raise on the UI thread after restoring the terminal
                result.set_exception(error)

        threading.Thread(target=fetch, daemon=True).start()
        step = 0
        while not result.done():
            rows, cols = screen.getmaxyx()
            x = max(1, (cols - 50) // 2)
            y = max(0, rows // 2 - 2)
            screen.erase()
            put(screen, y, x, " PHUB ", BRAND, bold=True)
            put(screen, y, x + 7, "CLI", TITLE, bold=True)
            put(screen, y + 2, x, "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"[step % 10], ACCENT)
            put(screen, y + 2, x + 2, label, TITLE, 48)
            put(screen, y + 4, x, "Esc  Cancel", MUTED)
            step += 1
            if screen.getch() == 27:
                raise KeyboardInterrupt
        return result.result()

    def pick(self, videos, label, page, has_next):
        if self.page != page:
            self.focus = 0
            self.query = ""
            self.enlarged = False
        self.page = page
        self.label = label
        self.has_next = has_next
        self.videos = videos
        self.filtering = False
        self.focus_time = time.monotonic()
        return curses.wrapper(self.run)

    def heading(self):
        put(self.screen, 1, 2, " PHUB ", BRAND, bold=True)
        put(self.screen, 1, 9, "CLI", TITLE, bold=True)
        put(self.screen, 1, 15, "╱", MUTED)
        put(self.screen, 1, 18, self.label, TITLE, self.cols - 47, True)
        if self.cols >= 58:
            page = f"Page {self.page}"
            put(self.screen, 1, self.cols - 13, page, ACCENT, bold=True)
            count = len(self.matches)
            last = self.start + len(self.visible)
            position = f"{self.start + 1}–{last} / {count}" if count else "0 results"
            put(self.screen, 1, self.cols - 29, position, MUTED, 14)
        put(self.screen, 2, 2, "─" * (self.cols - 4), RULE)
        if self.filtering or self.query:
            put(self.screen, 1, 14, " " * (self.cols - 43), TITLE)
            put(
                self.screen,
                1,
                15,
                "/ " + self.query + ("▏" if self.filtering else ""),
                ACCENT,
                max(5, self.cols - 45),
            )

    def footer(self):
        put(self.screen, self.rows - 3, 2, "─" * (self.cols - 4), RULE)
        if self.filtering:
            keys = [("Enter", "Apply"), ("Esc", "Clear")]
        else:
            keys = [
                ("↵", "Options"),
                ("Space", "Grid" if self.enlarged else "Enlarge"),
                ("/", "Filter"),
                ("Esc", "Back"),
            ]
            if self.cols >= 100:
                keys.insert(0, ("Click/W", "Watch"))
            if self.cols >= 116:
                keys.insert(0, ("↑↓←→", "Move"))
                keys.insert(2, ("T", "In terminal"))
        x = 2
        for key, label in keys:
            if x + len(key + label) + 2 > self.cols - 22:
                break
            put(self.screen, self.rows - 2, x, key, ACCENT, bold=True)
            put(self.screen, self.rows - 2, x + len(key) + 1, label, TITLE)
            x += len(key + label) + 4
        if self.page > 1:
            put(self.screen, self.rows - 2, self.cols - 21, "‹ PgUp", ACCENT)
        if self.has_next:
            put(self.screen, self.rows - 2, self.cols - 11, "PgDn ›", ACCENT)

    def tile(self, video, index, col, row, width, height):
        focused = index == self.focus
        self.targets.append((col, row, width, height + 3, index))
        image = self.thumbs.best(video.key)
        if not image:
            message = (
                "Preview unavailable"
                if (video.key, False) in self.thumbs.images
                else "Loading…"
            )
            for y in range(row, row + height):
                put(self.screen, y, col, " " * width, PANEL)
            put(self.screen, row + height // 2, col, message.center(width), PANEL)
        color = ACCENT if focused else TITLE
        put(
            self.screen,
            row + height,
            col,
            "━" * width if focused else "─" * width,
            ACCENT if focused else RULE,
        )
        put(self.screen, row + height + 1, col, video.title, color, width, True)
        details = "  ·  ".join(
            part for part in (video.duration, video.views, video.channel) if part
        )
        put(self.screen, row + height + 2, col, details, MUTED, width)
        return image

    def draw(self):
        self.screen.erase()
        self.targets = []
        placements = {}
        if self.rows < 13 or self.cols < 40:
            put(self.screen, 1, 1, "Enlarge the terminal or press Esc.", ACCENT)
        else:
            self.heading()
            self.footer()
            if not self.matches:
                put(
                    self.screen,
                    5,
                    2,
                    "No matching titles. Press Esc to clear the filter.",
                    MUTED,
                )
            for i, video in enumerate(self.visible):
                row = 4 + (i // self.columns) * (self.height + 5)
                col = self.left + (i % self.columns) * (self.width + 3)
                image = self.tile(
                    video, self.start + i, col, row, self.width, self.height
                )
                if image:
                    placements[self.first_id + i] = (
                        image,
                        col,
                        row,
                        self.width,
                        self.height,
                    )

        self.screen.refresh()
        for ident, old in self.images.items():
            if placements.get(ident) != old:
                sys.stdout.write(graphic(f"a=d,d=I,i={ident}"))
        for ident, new in placements.items():
            if self.images.get(ident) != new:
                image, x, y, width, height = new
                display(image, ident, x, y, width, height, self.cell)
        self.images = placements
        sys.stdout.flush()

    def move(self, offset):
        self.focus = max(0, min(len(self.matches) - 1, self.focus + offset))
        self.focus_time = time.monotonic()

    def mouse(self):
        try:
            _, x, y, _, button = curses.getmouse()
        except curses.error:
            return None
        if button & curses.BUTTON4_PRESSED:
            self.move(-self.columns)
        elif button & getattr(curses, "BUTTON5_PRESSED", 0):
            self.move(self.columns)
        elif button & CLICK:
            if y == self.rows - 2:
                if self.has_next and x >= self.cols - 11:
                    return "NEXT", ""
                if self.page > 1 and self.cols - 21 <= x < self.cols - 11:
                    return "PREV", ""
            for left, top, width, height, index in self.targets:
                if left <= x < left + width and top <= y < top + height:
                    self.focus = index
                    return self.matches[index].key, "1"
        return None

    def handle(self, key):
        if key == curses.KEY_RESIZE:
            self.cell = cell_size()
            self.screen.clear()
            self.clear_images()
        elif key == curses.KEY_MOUSE:
            return self.mouse()
        elif key == "\x1b" and (self.filtering or self.query):
            self.query = ""
            self.filtering = False
            self.focus = 0
        elif self.filtering:
            if key in ("\n", "\r", curses.KEY_ENTER):
                self.filtering = False
            elif key in ("\x7f", "\b", curses.KEY_BACKSPACE):
                self.query = self.query[:-1]
            elif isinstance(key, str) and key.isprintable():
                self.query += key
            self.focus = 0
        elif key == "/":
            self.filtering = True
        elif key == " " or (key == "\x1b" and self.enlarged):
            self.enlarged = not self.enlarged
        elif key in ("\x1b", "q", "Q"):
            return "", ""
        elif key in (curses.KEY_NPAGE, "n", "]") and self.has_next:
            return "NEXT", ""
        elif key in (curses.KEY_PPAGE, "p", "[") and self.page > 1:
            return "PREV", ""
        elif key in ("\n", "\r", curses.KEY_ENTER) and self.matches:
            return self.matches[self.focus].key, ""
        elif self.matches and isinstance(key, str) and key.lower() in ("w", "d", "t"):
            return self.matches[self.focus].key, {"w": "1", "d": "2", "t": "4"}[
                key.lower()
            ]
        else:
            offsets = {
                curses.KEY_LEFT: -1,
                curses.KEY_RIGHT: 1,
                curses.KEY_DOWN: self.columns,
                curses.KEY_UP: -self.columns,
                curses.KEY_HOME: -len(self.matches),
                curses.KEY_END: len(self.matches),
            }
            self.move(offsets.get(key, 0))
        return None

    def clear_images(self):
        for ident in self.images:
            sys.stdout.write(graphic(f"a=d,d=I,i={ident}"))
        self.images.clear()
        sys.stdout.flush()

    def run(self, screen):
        self.screen = screen
        self.first_id = (os.getpid() % 1000000) * 100 + 1
        self.cell = cell_size()
        configure()
        screen.timeout(100)
        changed = True
        try:
            while True:
                if changed:
                    self.rows, self.cols = screen.getmaxyx()
                    self.matches = [
                        v
                        for v in self.videos
                        if self.query.casefold() in v.title.casefold()
                    ]
                    self.columns, lines, self.width, self.height, self.left = layout(
                        self.cols,
                        self.rows,
                        self.cell,
                        self.enlarged,
                    )
                    count = self.columns * lines
                    self.start = self.focus // count * count
                    self.visible = self.matches[self.start : self.start + count]
                loaded = self.thumbs.collect()
                if self.matches:
                    selected = self.matches[self.focus]
                    self.thumbs.request(selected)
                    if self.enlarged or time.monotonic() - self.focus_time >= 0.65:
                        self.thumbs.request(selected, large=True)
                    for video in self.visible:
                        self.thumbs.request(video)
                if loaded or changed:
                    self.draw()
                    changed = False
                try:
                    key = screen.get_wch()
                except curses.error:
                    continue
                result = self.handle(key)
                if result is not None:
                    return result
                changed = True
        finally:
            self.clear_images()
