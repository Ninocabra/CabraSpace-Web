"""Pruebas del slug del último episodio de Coffee Break (tools/scraper_coffeebreak.py).

Ejecutar:  python -m unittest discover -s tools -p "test_coffeebreak_slug.py" -v   (o pytest tools/test_coffeebreak_slug.py)
Sin red: requests.get esta sustituido por un doble.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sanear  # noqa: E402
import scraper_coffeebreak as sc  # noqa: E402

NS = 'xmlns:acast="https://schema.acast.com/1.0/"'


def feed(link="https://señalyruido.com", episode_url="ep581b-riemann", title="Ep581_B: Riemann"):
    ep = f"<acast:episodeUrl>{episode_url}</acast:episodeUrl>" if episode_url is not None else ""
    return (f'<?xml version="1.0" encoding="utf-8"?><rss version="2.0" {NS}><channel><title>x</title>'
            f'<item><title>{title}</title><pubDate>Thu, 26 Nov 2026 20:12:22 GMT</pubDate>'
            f'<link>{link}</link>{ep}</item><item><title>old</title><link>https://a/episodes/old</link></item>'
            f'</channel></rss>').encode("utf-8")


def resp(content, status=200, chunks=None):
    """Streaming double: iter_content yields `chunks` (or content in 1000-byte pieces); records what was consumed."""
    r = mock.Mock(status_code=status, headers={})
    r.raise_for_status.side_effect = None if status == 200 else RuntimeError(f"HTTP {status}")
    r.consumed = 0

    def it(chunk_size=1):
        src = chunks if chunks is not None else (content[i:i + 1000] for i in range(0, len(content), 1000))
        for c in src:
            r.consumed += 1
            yield c
    r.iter_content.side_effect = it
    return r


class ExtractSlug(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(sc.extract_slug("https://shows.acast.com/coffee-break-senal-y-ruido/episodes/ep581b-x_Y"),
                         "ep581b-x_Y")

    def test_suffixes_and_whitespace_rejected_not_trimmed(self):
        for bad in ["https://x/episodes/ep1?x", "https://x/episodes/ep1#f", "https://x/episodes/ep1/", "https://x/episodes/ep1/../x",
                    "https://x/episodes/ep1\n", "https://x/episodes/ep1 ", 123, True, b"https://x/episodes/ep1"]:
            self.assertEqual(sc.extract_slug(bad), "", repr(bad))

    def test_malicious_or_empty_rejected(self):
        for bad in ['https://x/episodes/"><script>alert(1)</script>', "https://x/episodes/../x", "https://x/episodes/",
                    "https://x/episodes/a b", "https://x/episodes/a%22b", "", None, "https://señalyruido.com",
                    "https://x/episodes/" + "a" * 201]:
            self.assertEqual(sc.extract_slug(bad), "", bad)


class FetchLatest(unittest.TestCase):
    def test_valid_feed(self):
        with mock.patch.object(sc.requests, "get", return_value=resp(feed())) as g:
            out = sc.fetch_latest_episode()
        self.assertEqual(out, {"slug": "ep581b-riemann", "title": "Ep581_B: Riemann",
                               "pubDate": "Thu, 26 Nov 2026 20:12:22 GMT"})
        kw = g.call_args.kwargs
        self.assertTrue(kw.get("stream"))
        self.assertTrue(0 < kw["timeout"] <= 60 if isinstance(kw["timeout"], (int, float)) else all(0 < t <= 60 for t in kw["timeout"]))

    def test_fallback_to_episodes_link(self):
        c = feed(link="https://shows.acast.com/s/episodes/viejo-formato", episode_url=None)
        with mock.patch.object(sc.requests, "get", return_value=resp(c)):
            self.assertEqual(sc.fetch_latest_episode()["slug"], "viejo-formato")

    def test_malicious_slug_rejected(self):
        for ev in ['"><script>alert(1)</script>', "../x", ""]:
            c = feed(episode_url=ev.replace("<", "&lt;").replace(">", "&gt;"))
            with mock.patch.object(sc.requests, "get", return_value=resp(c)):
                self.assertIsNone(sc.fetch_latest_episode(), ev)

    def test_title_sanitised_before_truncating_and_nested_tags(self):
        c = feed(title="a&lt;scr&lt;b&gt;ipt&gt;x&lt;/scr&lt;/b&gt;ipt&gt; &lt;img src=x onerror=1")
        with mock.patch.object(sc.requests, "get", return_value=resp(c)):
            t = sc.fetch_latest_episode()["title"]
        self.assertNotIn("<", t)
        long_t = "x" * 299 + "&lt;b&gt;tail"
        with mock.patch.object(sc.requests, "get", return_value=resp(feed(title=long_t))):
            self.assertNotIn("<", sc.fetch_latest_episode()["title"])

    def test_title_tags_stripped(self):
        c = feed(title="Ep &lt;b&gt;1&lt;/b&gt; RMS &lt; 0.5")
        with mock.patch.object(sc.requests, "get", return_value=resp(c)):
            self.assertEqual(sc.fetch_latest_episode()["title"], "Ep 1 RMS < 0.5")

    def test_episodeurl_suffixes_rejected(self):
        for ev in ["ep1?x", "ep1/../x", "ep1#f", "ep1/", "a b"]:
            with mock.patch.object(sc.requests, "get", return_value=resp(feed(episode_url=ev))):
                self.assertIsNone(sc.fetch_latest_episode(), ev)

    def test_episodeurl_full_url_ok(self):
        c = feed(episode_url="https://shows.acast.com/s/episodes/ep9-ok")
        with mock.patch.object(sc.requests, "get", return_value=resp(c)):
            self.assertEqual(sc.fetch_latest_episode()["slug"], "ep9-ok")

    def test_doctype_entity_refused_all_encodings(self):
        text = ('<?xml version="1.0" encoding="%s"?><!DOCTYPE r [<!ENTITY a "x">]><rss><channel><item>'
                '<link>https://x/episodes/ok</link></item></channel></rss>')
        variants = {"utf-8": text % "utf-8", }
        for enc, codec, bom in (("UTF-16", "utf-16-le", b"\xff\xfe"), ("UTF-16", "utf-16-be", b"\xfe\xff"),
                                ("UTF-16", "utf-16-le", b""), ("UTF-16", "utf-16-be", b"")):
            variants[codec + (":bom" if bom else ":nobom")] = None
            raw = bom + (text % enc).encode(codec)
            with mock.patch.object(sc.requests, "get", return_value=resp(raw)):
                self.assertIsNone(sc.fetch_latest_episode(), codec + repr(bom))
        with mock.patch.object(sc.requests, "get", return_value=resp(variants["utf-8"].encode())):
            self.assertIsNone(sc.fetch_latest_episode())

    def test_legit_feed_with_doctype_text_in_content_is_accepted(self):
        body = ('<?xml version="1.0"?><rss><channel><item><title>t</title><link>https://x/episodes/ok</link>'
                '<description>&lt;!DOCTYPE html&gt; &lt;!ENTITY a&gt;</description>'
                '<summary><![CDATA[<!DOCTYPE html><!ENTITY x "y">]]></summary></item></channel></rss>').encode()
        with mock.patch.object(sc.requests, "get", return_value=resp(body)):
            self.assertEqual(sc.fetch_latest_episode()["slug"], "ok")

    def test_http_error_with_valid_body_is_none(self):
        with mock.patch.object(sc.requests, "get", return_value=resp(feed(), status=500)):
            self.assertIsNone(sc.fetch_latest_episode())

    def test_size_cap_aborts_while_streaming(self):
        endless = (b"x" * 1000 for _ in range(10**6))
        r = resp(b"", chunks=endless)
        with mock.patch.object(sc, "RSS_MAX_BYTES", 5000), mock.patch.object(sc.requests, "get", return_value=r):
            self.assertIsNone(sc.fetch_latest_episode())
        self.assertLess(r.consumed, 20)   # stopped right after the cap, did not read the endless body
        r.close.assert_called()

    def test_content_length_over_cap_refused(self):
        r = resp(feed())
        r.headers = {"Content-Length": str(sc.RSS_MAX_BYTES + 1)}
        with mock.patch.object(sc.requests, "get", return_value=r):
            self.assertIsNone(sc.fetch_latest_episode())
        self.assertEqual(r.consumed, 0)

    def test_total_deadline(self):
        ticks = iter([0, 1, 100, 200, 300, 400])
        slow = (b"<" for _ in range(10**6))
        with mock.patch.object(sc.time, "monotonic", side_effect=lambda: next(ticks)), \
                mock.patch.object(sc.requests, "get", return_value=resp(b"", chunks=slow)):
            self.assertIsNone(sc.fetch_latest_episode(deadline=10))

    def test_failures_return_none_not_raise(self):
        for side in (dict(side_effect=ConnectionError("down")), dict(return_value=resp(b"", 500)),
                     dict(return_value=resp(b"")),
                     dict(return_value=resp(b"<not xml"))):
            with mock.patch.object(sc.requests, "get", **side):
                self.assertIsNone(sc.fetch_latest_episode())


class KeepPrevious(unittest.TestCase):
    PREV = {"slug": "ep580-previo", "title": "Ep580", "pubDate": "Thu, 19 Nov 2026 19:06:53 GMT"}

    def _prev_file(self, data):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        p = os.path.join(d, "fragments_data.json")
        with open(p, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return p

    def test_rss_failure_keeps_previous(self):
        p = self._prev_file({"groups": {}, "latest_episode": self.PREV})
        with mock.patch.object(sc.requests, "get", side_effect=ConnectionError("down")):
            self.assertEqual(sc.resolve_latest_episode(p), (self.PREV, "reused"))

    def test_fresh_wins(self):
        p = self._prev_file({"groups": {}, "latest_episode": self.PREV})
        with mock.patch.object(sc.requests, "get", return_value=resp(feed())):
            ep, how = sc.resolve_latest_episode(p)
        self.assertEqual((ep["slug"], how), ("ep581b-riemann", "new"))

    def test_no_previous_file_no_crash(self):
        with mock.patch.object(sc.requests, "get", side_effect=ConnectionError("down")):
            self.assertEqual(sc.resolve_latest_episode("no-existe.json"), (None, "none"))

    def test_corrupt_previous_not_propagated(self):
        for bad in ['"><script>', "ep1?x", "ep1/../x", None, True, 123, "ep1\n", ["a"], ""]:
            p = self._prev_file({"latest_episode": {"slug": bad, "title": "t"}})
            with mock.patch.object(sc.requests, "get", side_effect=ConnectionError("down")):
                self.assertEqual(sc.resolve_latest_episode(p), (None, "none"), repr(bad))
        p = self._prev_file({"latest_episode": "ep1"})
        with mock.patch.object(sc.requests, "get", side_effect=ConnectionError("down")):
            self.assertEqual(sc.resolve_latest_episode(p), (None, "none"))

    def test_previous_rebuilt_and_resanitised(self):
        p = self._prev_file({"latest_episode": {"slug": "ok", "title": "<b>t</b>", "pubDate": 5, "extra": "<x>"}})
        with mock.patch.object(sc.requests, "get", side_effect=ConnectionError("down")):
            self.assertEqual(sc.resolve_latest_episode(p), ({"slug": "ok", "title": "t", "pubDate": ""}, "reused"))

    def test_failure_prints_reason(self):
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf), mock.patch.object(sc.requests, "get", side_effect=ConnectionError("down")):
            sc.fetch_latest_episode()
        self.assertIn("Warning", buf.getvalue())
        self.assertIn("ConnectionError", buf.getvalue())


class Sanear(unittest.TestCase):
    def test_nested_tags_do_not_recompose(self):
        self.assertNotIn("<", sanear._clean("<scr<b>ipt>alert(1)</scr</b>ipt>"))

    def test_unclosed_tail_dropped(self):
        self.assertEqual(sanear._clean("hola <img src=x onerror=1"), "hola ")
        self.assertEqual(sanear._clean("a <b <i>"), "a ")

    def test_plain_comparisons_kept(self):
        for t in ("RMS < 0.5", "Script > Utilities", "a < b > c", "x<3 y>2"):
            self.assertEqual(sanear._clean(t), t)

    def test_normal_tags_still_stripped(self):
        self.assertEqual(sanear._clean("<p>uno <em>dos</em></p>"), "uno dos")


if __name__ == "__main__":
    unittest.main()
