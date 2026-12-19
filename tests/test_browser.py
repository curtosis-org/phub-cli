import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "modules"))
import browser
import query
import results

try:
    import gallery
    import thumbnails
except ImportError:
    gallery = None


def response(path, html, status=200):
    result = requests.Response()
    result.status_code = status
    result.url = results.SITE + path
    result._content = html.encode()
    result.encoding = "utf-8"
    result._content_consumed = True
    return result


LISTING = """
<ul id="hottestMenuSection"><li><a href="/view_video.php?viewkey=menu" title="Menu"></a></li></ul>
<ul id="videoSearchResult">
  <li class="videoblock">
    <a href="/view_video.php?viewkey=k123" title="Sample | title&#10;line">
      <img src="/placeholder" data-mediumthumb="https://img.phncdn.com/preview.webp">
    </a>
    <a href="/view_video.php?viewkey=k123" title="Duplicate"></a>
    <var class="duration">10:21</var>
    <span class="views">12K views</span>
    <div class="usernameWrap"><a>Studio</a></div>
  </li>
</ul>
<ul id="bottomVideos"><li><a href="/view_video.php?viewkey=other" title="Unrelated"></a></li></ul>
"""


class ListingTests(unittest.TestCase):
    @patch("results.requests.get")
    def test_redirected_category_omits_first_page_and_uses_actual_next_link(self, get):
        get.side_effect = [
            response(
                "/video/search?search=ai",
                '<link rel="next" href="?search=ai&amp;page=2">' + LISTING,
            ),
            response("/video/search?search=ai&page=2", LISTING),
        ]
        rows, next_link = results.load_page("category", "2421|AI")
        self.assertEqual(get.call_args.kwargs["params"], {"c": "2421"})
        self.assertEqual(next_link, "/video/search?search=ai&page=2")
        self.assertEqual(
            rows,
            [
                results.Video(
                    "k123",
                    "Sample | title line",
                    "https://img.phncdn.com/preview.webp",
                    "10:21",
                    "Studio",
                    "12K views",
                )
            ],
        )
        self.assertEqual(results.load_page("next", next_link), (rows, ""))
        self.assertEqual(get.call_args.args[0], results.SITE + next_link)

    @patch("results.requests.get")
    def test_section_category_follows_directory_link_by_id(self, get):
        directory = """
            <li data-category="151"><a href="/unrelated"></a></li>
            <li data-category="1511"><a href="/lesbian/video/search?search=arab"></a></li>
        """
        get.side_effect = [
            response("/lesbian/categories", directory),
            response("/lesbian/video/search?search=arab", LISTING),
        ]
        videos, _ = results.load_page("category", "1511|Arab Lesbian")
        self.assertEqual(videos[0].key, "k123")
        self.assertEqual(
            [call.args[0] for call in get.call_args_list],
            [
                results.SITE + "/lesbian/categories",
                results.SITE + "/lesbian/video/search?search=arab",
            ],
        )

    @patch("results.requests.get")
    def test_legacy_numeric_id_recovers_from_404_without_using_error_page_links(
        self, get
    ):
        get.side_effect = [
            response("/video?c=1511", LISTING.replace("k123", "wrong"), 404),
            response(
                "/lesbian/categories",
                '<li data-category="1511"><a href="/path"></a></li>',
            ),
            response("/path", LISTING),
        ]
        self.assertEqual(results.load_page("category", "1511")[0][0].key, "k123")

    @patch("results.requests.get")
    def test_server_failure_does_not_trigger_directory_fallback(self, get):
        get.return_value = response("/video?c=1", LISTING, 503)
        with self.assertRaises(requests.HTTPError):
            results.load_page("category", "1|Example")
        get.assert_called_once()

    @patch("results.requests.get")
    def test_brief_timeout_retries_the_current_page(self, get):
        get.side_effect = [requests.ReadTimeout(), response("/video", LISTING)]
        videos, _ = results.load_page("category", "1")
        self.assertEqual(videos[0].key, "k123")
        self.assertEqual(get.call_count, 2)

    @patch("results.requests.get")
    def test_external_next_link_is_ignored(self, get):
        get.return_value = response(
            "/video", '<link rel="next" href="//other.example/page">' + LISTING
        )
        self.assertEqual(results.load_page("category", "1")[1], "")

    @patch("browser.get_gallery")
    @patch("browser.load_page")
    def test_previous_page_uses_cached_results(self, load, get_gallery):
        video = results.Video("sample", "Sample")
        load.side_effect = [([video], "/video?page=2"), ([video], "")]
        get_gallery.return_value.loading.side_effect = lambda _label, load: load()
        get_gallery.return_value.pick.side_effect = [
            ("NEXT", ""),
            ("PREV", ""),
            ("", ""),
        ]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(browser.browse("Videos", "category", "1"), 0)
        self.assertEqual(load.call_count, 2)

    @patch("query.requests.Session")
    def test_suggestions_use_current_public_form_and_ignore_invalid_entries(
        self, session
    ):
        client = session.return_value.__enter__.return_value
        client.get.side_effect = [
            response(
                "/",
                '<input id="searchInput" data-token="current" data-orientation="straight">',
            ),
            response("/api", '{"queries":["travel", null, "", "travel tips"]}'),
        ]
        self.assertEqual(query.suggestions("tra"), ["travel", "travel tips"])
        self.assertEqual(client.get.call_args.kwargs["params"]["token"], "current")


@unittest.skipIf(gallery is None, "Install Pillow for preview tests")
class GalleryTests(unittest.TestCase):
    def test_gallery_shortcuts_use_the_focused_video(self):
        picker = gallery.Gallery()
        picker.matches = [
            results.Video("first", "First"),
            results.Video("second", "Second"),
        ]
        picker.focus = 1
        picker.filtering = False
        for key, action in (("T", "4"), ("t", "4"), ("w", "1"), ("D", "2"), ("\n", "")):
            self.assertEqual(picker.handle(key), ("second", action))

    def test_mouse_activation_uses_clicked_tile(self):
        picker = gallery.Gallery()
        picker.cols, picker.rows = 120, 40
        picker.matches = [
            results.Video("first", "First"),
            results.Video("second", "Second"),
        ]
        picker.targets = [(2, 4, 36, 12, 0), (42, 4, 36, 12, 1)]
        for event in (gallery.curses.BUTTON1_CLICKED, gallery.curses.BUTTON1_PRESSED):
            with patch("gallery.curses.getmouse", return_value=(0, 51, 10, 0, event)):
                self.assertEqual(picker.mouse(), ("second", "1"))

    def test_layout_fits_terminal(self):
        for cols, rows in ((40, 13), (80, 24), (132, 42), (192, 52)):
            for large in (True, False):
                columns, lines, width, height, left = gallery.layout(
                    cols, rows, (9, 18), large
                )
                self.assertLessEqual(left + columns * (width + 3) - 3, cols)
                self.assertLessEqual(lines * (height + 5), rows - 7 + 2)
                self.assertGreaterEqual(width, 1)

    def test_high_resolution_replaces_smaller_thumbnail_only_on_success(self):
        cache = thumbnails.Thumbnails()
        small, large = Mock(width=320, height=180), Mock(width=640, height=360)
        cache.images[("sample", False)] = small
        cache.images[("sample", True)] = None
        self.assertIs(cache.best("sample"), small)
        cache.images[("sample", True)] = large
        self.assertIs(cache.best("sample"), large)
        cache.images[("sample", False)] = large
        cache.images[("sample", True)] = small
        self.assertIs(cache.best("sample"), large)

    @patch("thumbnails.get_image")
    def test_temporary_image_failure_gets_one_retry(self, get):
        image = Mock(width=320, height=180)
        for last_result in (image, requests.ConnectionError()):
            cache = thumbnails.Thumbnails()
            get.reset_mock()
            get.side_effect = [requests.ReadTimeout(), last_result]
            cache.pending.add(("key", False))
            cache._load(
                results.Video("key", "Test", "https://img.phncdn.com/a.webp"), False
            )
            cache.collect()
            self.assertFalse(cache.pending)
            self.assertEqual(get.call_count, 2)
            self.assertIs(cache.best("key"), image if last_result is image else None)

    @patch("thumbnails.requests.get")
    def test_cover_request_stops_after_reading_image_metadata(self, get):
        def chunks(size):
            yield b'<html><head><meta property="og:image" '
            yield b'content="https://img.phncdn.com/cover.jpg">'
            self.fail("read past the image metadata")

        get.return_value.__enter__.return_value.iter_content.side_effect = chunks
        self.assertEqual(
            thumbnails.cover_url("key"), "https://img.phncdn.com/cover.jpg"
        )

    @patch("thumbnails.requests.get")
    def test_bad_image_or_unknown_host_falls_back_to_title(self, get):
        self.assertIsNone(
            thumbnails.get_image("https://cdn.phncdn.com.other.example/x.webp")
        )
        get.assert_not_called()
        get.return_value = response("/image", "not a webp")
        get.return_value.headers["Content-Type"] = "image/webp"
        cache = thumbnails.Thumbnails()
        cache.pending.add(("key", False))
        cache._load(
            results.Video("key", "Test", "https://img.phncdn.com/bad.webp"), False
        )
        cache.collect()
        self.assertFalse(cache.pending)
        self.assertIsNone(cache.best("key"))
