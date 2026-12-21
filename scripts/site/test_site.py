#!/usr/bin/env python3
"""Checks for the results site. Run: python3 scripts/site/test_site.py

Proves that (a) every number and chart point on index.html is a lookup into data/sealed-metrics.json,
(b) every configuration the explorer offers is a real result record, and (c) nothing on the page lets a
visitor set a chart value by hand (static scan + an in-browser audit in headless Chrome).
"""
import functools
import hashlib
import html
import http.server
import json
import os
import re
import shutil
import socketserver
import subprocess
import sys
import tempfile
import threading
import unittest
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import data as D  # noqa: E402

ROOT = D.ROOT
INDEX = os.path.join(ROOT, "index.html")
DATA = D.load()


def read_index(path=INDEX):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def payload(page):
    m = re.search(r'<script type="application/json" id="n5-data">(.*?)</script>', page, re.S)
    return json.loads(m.group(1).replace("<\\/", "</"))


class Spans(HTMLParser):
    """Collect <span class="m"> lookups and the visible text outside them."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.spans, self.outside = [], []
        self._in, self._skip, self._cur = 0, 0, None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style", "head"):
            self._skip += 1
        if tag == "span" and a.get("class") == "m":
            self._in += 1
            self._cur = {"src": a.get("data-src"), "kind": a.get("data-kind"), "derive": a.get("data-derive"), "text": ""}
        elif self._in:
            self._in += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head"):
            self._skip -= 1
        if self._in:
            self._in -= 1
            if self._in == 0 and self._cur is not None:
                self.spans.append(self._cur)
                self._cur = None

    def handle_data(self, d):
        if self._skip:
            return
        if self._in:
            self._cur["text"] += d
        else:
            self.outside.append(d)


# Measurement-looking text outside a lookup. A number glued to letters (tg128, pp512, Gen4) is a label.
MEASUREMENT = re.compile(r"(?<![A-Za-z\d.])\d[\d,.]*\s?(GB/s|MB/s|TiB|IOPS|tok/s|%|°C|×|s\b|min\b)")
# The only allowed exceptions: protocol parameters and label definitions, not results.
STATIC_OK = [
    r"filled to 50\s?% with",   # stage-7 fill level (protocol parameter)
    r"after the same 50\s?% fill",
    r"50\s?% fill, idle",
    r"so 100\s?% is the best",  # explorer axis definition
    r"≥2× spread",              # PROVISIONAL label definition
    r"\b[245]× ?(4 TB|28 TB|×1|10GbE)",  # drive / port counts (5× 4 TB, 5× 28 TB, 4× ×1, 2×10GbE)
]


class TestNumbersTraceToData(unittest.TestCase):
    def setUp(self):
        self.page = read_index()
        p = Spans()
        p.feed(self.page)
        self.parser = p

    def test_index_is_current_build(self):
        r = subprocess.run([sys.executable, os.path.join(HERE, "build.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_report_addendum_is_current(self):
        r = subprocess.run([sys.executable, os.path.join(HERE, "report_hdd.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_every_number_span_resolves(self):
        self.assertGreater(len(self.parser.spans), 150)
        for sp in self.parser.spans:
            if sp["derive"]:
                v, kind = D.derive(DATA, sp["derive"], sp["src"].split("|"))
            else:
                v, kind = D.resolve(DATA, sp["src"]), sp["kind"]
            self.assertEqual(D.fmt_number(v, kind), sp["text"].strip(), sp["src"])

    def test_no_measurement_outside_a_lookup(self):
        text = re.sub(r"\s+", " ", " ".join(self.parser.outside))
        hits = []
        for mt in MEASUREMENT.finditer(text):
            frag = text[max(0, mt.start() - 25): mt.end() + 12]
            if not any(re.search(pat, frag) for pat in STATIC_OK):
                hits.append(frag.strip())
        self.assertEqual(hits, [], "numbers with units that are not sealed lookups")


class TestChartsAndExplorer(unittest.TestCase):
    def setUp(self):
        self.p = payload(read_index())

    def test_inference_uses_measured_context_depths(self):
        depth = next(chart for chart in self.p["charts"] if chart["id"] == "c-ai-depth")
        self.assertEqual(depth["x_values"], [0, 4096, 16384, 32768])
        for series in depth["series"]:
            for x_value, path in zip(depth["x_values"], series["src"]):
                self.assertIn(f"&depth={x_value}&", path)

    def test_charts_state_direction_and_are_sorted(self):
        page = read_index()
        for c in self.p["charts"]:
            with self.subTest(chart=c["id"]):
                self.assertIn(c["better"], ("higher", "lower"))
                title = re.search(rf'<figcaption id="{re.escape(c["id"])}-title">(.*?)</figcaption>', page).group(1)
                self.assertIn(f'{c["better"].capitalize()} is better', title)
                line = "x_values" in c
                vals = [s["values"][0] for s in c["series"]] if line else c["series"][0]["values"]
                self.assertNotIn(None, vals)
                self.assertEqual(vals, sorted(vals, reverse=c["better"] == "higher"))

    def test_results_sections_explain_how_to_read_them(self):
        page = read_index()
        for sid in ("hardware", "method", "optimal", "ai-box", "vm-server", "archive", "big-models", "tiers", "avoid",
                    "explore", "data", "competitive"):
            body = re.search(rf'<section id="{sid}".*?</section>', page, re.S).group(0)
            self.assertEqual(body.count('class="reading"'), 1, sid)

    def test_reader_facing_text_has_no_lab_bookkeeping(self):
        """Readers want results: no run dates, drive labels, or lists of what was not tested."""
        for path in (INDEX, RT.REPORT):
            text = re.sub(r"<(script|style)\b.*?</\1>|<[^>]+>", " ", read_index(path), flags=re.S)
            for bad in (r"\bSN\d", r"\bUTC\b", r"\bSeptember\b", r"not (yet )?(been )?(tested|measured|benchmarked)\b", r"\bretake\b",
                        r"\bunverified\b", r"\bSUPERSEDED\b", r"(?<!Generated )\b2026-\d\d-\d\d"):
                self.assertIsNone(re.search(bad, text), f"{os.path.relpath(path, ROOT)}: {bad}")

    def test_single_stream_warning_cites_one_job(self):
        warning = re.search(r"<h3>btrfs raid10 for single-stream reads</h3>\s*<p>(.*?)</p>", read_index())
        self.assertIsNotNone(warning)
        sources = re.findall(r'data-src="([^"]+)"', warning.group(1))
        self.assertEqual(len(sources), 2)
        self.assertTrue(all("STO-01_seq_read_1M_j1" in path for path in sources))

    def test_static_chart_points_are_sealed_values(self):
        n = 0
        for c in self.p["charts"]:
            for s in c["series"]:
                self.assertEqual(len(s["values"]), len(c["labels"]))
                for v, src in zip(s["values"], s["src"]):
                    if src is None:
                        self.assertIsNone(v)
                        continue
                    self.assertEqual(v, D.resolve(DATA, src), src)
                    n += 1
        self.assertGreater(n, 30)

    def test_every_selectable_config_is_a_result_record(self):
        sections = {"cold": {"zfs_stage12_cold", "fs_controls_cold", "hdd_cold"}, "metadata": {"zfs_stage12_metadata", "hdd_metadata"},
                    "warm": {"fs_controls_warm"}}
        axes = {a["key"] for a in self.p["explorer"]["axes"]}
        total = 0
        for r in self.p["explorer"]["regimes"]:
            want = sorted(e["layout_full"] for sec in sections[r["id"]] for e in DATA[sec])
            got = sorted(c["layout_full"] for c in r["configs"])
            self.assertEqual(got, want, f"regime {r['id']} offers exactly the records in {sections[r['id']]}")
            for c in r["configs"]:
                total += 1
                sec = c["base"].split("[", 1)[0]
                self.assertIn(sec, sections[r["id"]])
                rec = D.resolve(DATA, c["base"])
                self.assertEqual(rec["layout_full"], c["layout_full"])
                self.assertEqual(set(c["values"]), axes)
                for k, v in c["values"].items():
                    src = c["src"][k]
                    if v is None:
                        t = D.resolve(DATA, src.rsplit(".", 1)[0])
                        self.assertFalse(t.get("publishable"), f"{src} hidden but publishable")
                        self.assertIn(c["notes"][k], ("non-steady", "no figure"))
                    else:
                        self.assertEqual(v, D.resolve(DATA, src), src)
        self.assertEqual(total, 34)

    def test_no_free_value_controls_in_source(self):
        page = read_index()
        with open(os.path.join(ROOT, "js", "results-charts.js"), encoding="utf-8") as fh:
            js = fh.read()
        for bad in [r'type="(range|number|text)"', r"contenteditable", r"<select", r"<textarea"]:
            self.assertIsNone(re.search(bad, page), bad)
        for bad in [r'type\s*=\s*"(range|number|text)"', r"dragData|chartjs-plugin-drag|onDrag", r"contentEditable", r"createElement\(\"(select|textarea)\"\)"]:
            self.assertIsNone(re.search(bad, js), bad)
        self.assertNotIn("interactive-compare.js", page)
        self.assertFalse(os.path.exists(os.path.join(ROOT, "js", "interactive-compare.js")))


FACES = ("Ubuntu", "Orbitron", "Intel One Mono")
PAGES = ("index.html", "matrix/index.html", "telemetry-viz/index.html", "report/index.html")
LICENCES = {"ubuntu": "LICENCE.txt", "orbitron": "OFL.txt", "intel-one-mono": "OFL.txt"}


class AssetVersions(unittest.TestCase):
    def test_local_assets_carry_their_content_hash(self):
        """Browsers cache assets for ten minutes or more; a new page must never pair with an old stylesheet."""
        page = read_index(os.path.join(ROOT, "index.html"))
        urls = re.findall(r'(?:href|src)="((?:css|js|media/photos)/[^"]+)"', page)
        self.assertGreaterEqual(len(urls), 6)
        for url in urls:
            rel, _, version = url.partition("?v=")
            with open(os.path.join(ROOT, rel), "rb") as fh:
                self.assertEqual(version, hashlib.sha256(fh.read()).hexdigest()[:10], url)


def page_css(rel, page=None):
    """Inline <style> blocks plus every local stylesheet the page links, as (css, base_dir) pairs."""
    path = os.path.join(ROOT, rel)
    page = read_index(path) if page is None else page
    out = [(m, os.path.dirname(path)) for m in re.findall(r"<style[^>]*>(.*?)</style>", page, re.S)]
    for href in re.findall(r'<link[^>]+rel="stylesheet"[^>]+href="([^"]+)"', page):
        href = href.split("?")[0]
        if re.match(r"[a-z]+:|//", href):
            continue
        css = os.path.normpath(os.path.join(os.path.dirname(path), href))
        with open(css, encoding="utf-8") as fh:
            out.append((fh.read(), os.path.dirname(css)))
    return out


def font_faces(css_list):
    """{family: [resolved src paths or data: marker]} for every @font-face in the given CSS."""
    faces = {}
    for css, base in css_list:
        for block in re.findall(r"@font-face\s*{(.*?)}", css, re.S):
            fam = re.search(r"font-family:\s*['\"]?([^;'\"]+)", block).group(1).strip()
            for u in re.findall(r"url\(\s*['\"]?([^)'\"]+)", block):
                faces.setdefault(fam, []).append(u if u.startswith("data:") else os.path.normpath(os.path.join(base, u)))
    return faces


class TestTypefaces(unittest.TestCase):
    """The Oct 17 promote dropped the Google Fonts link and the site fell back to system sans. Every page
    must carry its own @font-face for all three faces, from files that exist, with no third-party fetch."""

    def check_page(self, rel, page=None):
        faces = font_faces(page_css(rel, page))
        for fam in FACES:
            self.assertIn(fam, faces, f"{rel}: no @font-face for {fam}")
            for src in faces[fam]:
                if not src.startswith("data:"):
                    self.assertTrue(os.path.isfile(src), f"{rel}: {fam} font file missing: {os.path.relpath(src, ROOT)}")

    def test_built_index_has_all_faces(self):
        build = __import__("build")
        self.check_page("index.html", build.page())
        self.check_page("index.html")

    def test_every_page_has_all_faces(self):
        for rel in PAGES:
            with self.subTest(page=rel):
                self.check_page(rel)

    def test_theme_tokens_name_the_faces(self):
        with open(os.path.join(ROOT, "css", "theme.css"), encoding="utf-8") as fh:
            css = fh.read()
        self.assertRegex(css, r'--font:\s*"Ubuntu"')
        self.assertRegex(css, r'--display:\s*"Orbitron"')
        self.assertRegex(css, r'--mono:\s*"Intel One Mono"')

    def test_no_third_party_font_requests(self):
        for rel in PAGES:
            css = "".join(c for c, _ in page_css(rel))
            self.assertNotRegex(read_index(os.path.join(ROOT, rel)) + css, r"fonts\.(googleapis|gstatic)\.com|use\.typekit|@import\s+url\(\s*['\"]?https?:", rel)

    def test_font_licences_ship(self):
        for d, lic in LICENCES.items():
            self.assertTrue(os.path.isfile(os.path.join(ROOT, "fonts", d, lic)), f"fonts/{d}/{lic} missing")


import report_tokens as RT  # noqa: E402


def _lum(hexc):
    h = hexc.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    ch = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    ch = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in ch]
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]


def contrast(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def report_colour_drift(page, modes):
    """Every way the report's colours can drift from css/theme.css, as a list of messages."""
    fails = []
    root = {k: v.strip().lower() for k, v in RT.report_root(page).items()}
    dark = modes["dark"]
    for k in RT.REPORT_TOKENS:
        if root.get(k) != dark[k]:
            fails.append(f"--{k}: report {root.get(k)} != theme dark {dark[k]}")
    for k, v in RT.REPORT_LOCAL.items():
        if root.get(k) != v:
            fails.append(f"--{k}: report {root.get(k)} != {v}")
    for k in set(root) - set(RT.REPORT_TOKENS) - set(RT.REPORT_LOCAL):
        fails.append(f"--{k}: report-only token not in theme.css")
    # Chart SVGs carry literal colours; each must be a theme (dark) colour or the report text ramp.
    allowed = {v for v in dark.values() if re.fullmatch(r"#[0-9a-f]{6}", v)} | set(RT.REPORT_LOCAL.values())
    body = re.sub(r"url\(data:[^)]*\)", "", page)
    for h in sorted({h.lower() for h in re.findall(r"#[0-9a-fA-F]{6}\b", body)} - allowed):
        fails.append(f"{h}: colour in report not in theme.css")
    used = set(re.findall(r"var\(--([a-z0-9-]+)", page)) - {"c"}
    for k in sorted(used - set(root)):
        fails.append(f"var(--{k}) used but not defined in the report :root")
    return fails


class TestPalette(unittest.TestCase):
    """One palette: css/theme.css. The self-contained final report inlines it under the same names."""

    @classmethod
    def setUpClass(cls):
        cls.modes = RT.theme_modes()
        cls.page = read_index(RT.REPORT)

    def test_series_tokens_in_every_theme_block(self):
        for mode in ("light", "dark", "auto"):
            for k in RT.SERIES + ("link", "warn", "bad"):
                self.assertIn(k, self.modes["_raw"][mode], f"--{k} missing from {mode} block")

    def test_explicit_dark_matches_system_dark(self):
        self.assertEqual(self.modes["dark"], self.modes["auto"],
                         "html[data-theme=dark] and the prefers-color-scheme block disagree")

    def test_report_series_colours_match_theme(self):
        self.assertEqual(report_colour_drift(self.page, self.modes), [])
        self.assertEqual(RT.main([]), 0, "report :root stale: run scripts/site/report_tokens.py --write")

    def test_drift_is_caught(self):
        """Negative control: nudging one series colour in the report must fail the check."""
        bad = self.page.replace("--btrfs:#a78bfa", "--btrfs:#a78bfb", 1)
        self.assertNotEqual(bad, self.page)
        self.assertTrue(any("--btrfs" in f for f in report_colour_drift(bad, self.modes)))
        bad = self.page.replace('fill="#a78bfa"', 'fill="#a78bf0"', 1)
        self.assertTrue(any("#a78bf0" in f for f in report_colour_drift(bad, self.modes)))

    def test_series_text_contrast(self):
        """Series colours label text, so each must clear WCAG AA (4.5:1) on its theme background."""
        for mode in ("light", "dark"):
            bg = self.modes[mode]["bg"]
            for k in ("btrfs", "mdadm", "vendor", "raidz2", "control", "series-alt", "link"):
                with self.subTest(mode=mode, token=k):
                    self.assertGreaterEqual(contrast(self.modes[mode][k], bg), 4.5)

    def test_chrome_text_contrast(self):
        """Text-bearing chrome tokens clear AA on the page and on the band/card colours (light DEMO chip was 4.46:1)."""
        for mode in ("light", "dark"):
            t = self.modes[mode]
            for k in ("ink", "ink-soft", "muted", "accent-text", "link", "demo-chip"):
                for bg in ("bg", "bg-elevated", "surface"):
                    with self.subTest(mode=mode, token=k, on=bg):
                        self.assertGreaterEqual(contrast(t[k], t[bg]), 4.5)
        for k, v in RT.REPORT_LOCAL.items():  # report text ramp, incl. 10.5 px footnotes (was 3.16:1)
            for bg in ("bg", "surface"):
                with self.subTest(token=k, on=bg):
                    self.assertGreaterEqual(contrast(v, self.modes["dark"][bg]), 4.5)

    def test_chart_series_name_tokens(self):
        """Home-page chart series are theme tokens, and AI charts never borrow a storage-layout colour."""
        layout = {"raid10", "raidz1", "raidz2", "btrfs", "mdadm", "vendor", "control"}
        for spec in payload(read_index())["charts"]:
            for s in spec["series"]:
                with self.subTest(chart=spec["id"], series=s["label"]):
                    self.assertRegex(s["color"], r"^--[a-z0-9-]+$")
                    self.assertIn(s["color"][2:], self.modes["light"])
                    if spec["id"].startswith("c-ai"):
                        self.assertNotIn(s["color"][2:], layout)


def chrome():
    for c in ("google-chrome", "chromium", "chromium-browser"):
        p = shutil.which(c)
        if p:
            return p
    return None


def run_audit(root):
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=root)
    handler.log_message = lambda *a, **k: None
    with socketserver.TCPServer(("127.0.0.1", 0), handler) as srv:
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        url = f"http://127.0.0.1:{srv.server_address[1]}/index.html?selftest"
        out = subprocess.run([chrome(), "--headless=new", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=10000",
                              "--dump-dom", url], capture_output=True, text=True, timeout=120).stdout
        srv.shutdown()
    m = re.search(r'<pre id="n5-selftest">(.*?)</pre>', out, re.S)
    return json.loads(html.unescape(m.group(1))) if m else None



# Generic (no named host) leak scan of the site tree that promote publishes.
# Named-host / private-repo checks live in the lab-only tests/test_promote_public_scrub.py,
# because this file is itself promoted.
_SITE_LEAK = re.compile(
    r"(?i)(results/\d{4}-\d{2}-\d{2}|\b[a-z0-9._-]+-sut\b|"
    r"\b\d{4}-\d{2}-\d{2}-\d{2}\.\d{2}-[a-z0-9._-]+\b)"
)
_SITE_SKIP = {".png", ".pdf", ".woff", ".woff2", ".ttf", ".otf", ".jpg", ".jpeg", ".gif", ".webp", ".pyc"}
_SITE_EXCLUDE_ROOT = {"README.md", "pages.workflow.yml"}
_SITE_EXCLUDE_NAMES = {"test-cases-index.full.json", "test-cases-index.public.json"}


class TestPromotedSiteHasNoLabLeaks(unittest.TestCase):
    def test_site_tree_has_no_result_dirs_or_sut_hosts(self):
        found = []
        for dirpath, dirnames, filenames in os.walk(ROOT):
            dirnames[:] = [d for d in dirnames if d not in {"__pycache__", "node_modules"}]
            for name in filenames:
                path = os.path.join(dirpath, name)
                rel = os.path.relpath(path, ROOT)
                if rel in _SITE_EXCLUDE_ROOT or name in _SITE_EXCLUDE_NAMES:
                    continue
                if os.path.splitext(name)[1].lower() in _SITE_SKIP:
                    continue
                try:
                    text = open(path, encoding="utf-8").read()
                except (UnicodeDecodeError, OSError):
                    continue
                hits = sorted(set(_SITE_LEAK.findall(text)))
                # findall with a group returns the group; flatten
                flat = []
                for h in hits:
                    flat.append(h if isinstance(h, str) else h[0])
                if flat:
                    found.append(f"{rel}: {flat}")
        self.assertEqual(found, [], "site/ still contains result directories or SUT hostnames")


@unittest.skipUnless(chrome(), "headless Chrome not installed")
class TestBrowserAudit(unittest.TestCase):
    def test_audit_passes(self):
        res = run_audit(ROOT)
        self.assertIsNotNone(res, "selftest did not run")
        self.assertTrue(res["ok"], res["fails"])
        self.assertEqual(res["checked"]["explorer_configs"], 34)
        self.assertGreater(res["checked"]["static_points"], 30)

    def test_audit_catches_a_slider(self):
        """Negative control: the audit must fail if anyone adds a value control back."""
        tmp = tempfile.mkdtemp()
        try:
            for d in ("css", "js", "data", "fonts"):
                shutil.copytree(os.path.join(ROOT, d), os.path.join(tmp, d))
            page = read_index().replace('<div id="ex-table"></div>',
                                        '<div id="ex-table"></div><input type="range" min="0" max="100" value="30">')
            open(os.path.join(tmp, "index.html"), "w", encoding="utf-8").write(page)
            res = run_audit(tmp)
            self.assertIsNotNone(res)
            self.assertFalse(res["ok"])
            self.assertTrue(any("free-value control" in f for f in res["fails"]), res["fails"])
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main(verbosity=2)
