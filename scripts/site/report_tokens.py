#!/usr/bin/env python3
"""Inline the shared theme's colour tokens into the self-contained final report.

report/index.html has to work offline as a single file (it is also the PDF print source), so it cannot
link css/theme.css. Instead its :root block is generated from theme.css's dark tokens, under the same
token names, and test_site.py fails if the two drift.

    python3 scripts/site/report_tokens.py          # check: exit 1 if the report's :root is stale
    python3 scripts/site/report_tokens.py --write  # rewrite the report's :root from theme.css
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
THEME = os.path.join(ROOT, "css", "theme.css")
REPORT = os.path.join(ROOT, "report", "index.html")

# Theme tokens the report uses, inlined with their dark values (the report is a dark print edition).
REPORT_TOKENS = ("bg", "surface", "bg-elevated", "grid", "accent", "raid10", "raidz1", "raidz2", "btrfs", "mdadm",
                 "vendor", "control", "series-alt", "link", "warn", "bad")
# Series colours: these must be identical in the report and the theme (test_site.py enforces it).
SERIES = ("raid10", "raidz1", "raidz2", "btrfs", "mdadm", "vendor", "control", "series-alt", "grid")
# The report's own text ramp. Kept report-scoped (distinct names) because it is baked into every chart SVG;
# Reckless Systems neutrals (charcoal family), all >= 4.5:1 on --surface. See DESIGN.md "Report text ramp".
REPORT_LOCAL = {"report-ink": "#e6e6e6", "report-muted": "#a3a3a3", "report-faint": "#909090"}

MARK = "/* colour tokens: css/theme.css (dark), inlined by scripts/site/report_tokens.py; do not edit by hand */"


def _decls(block):
    return dict(re.findall(r"--([a-z0-9-]+)\s*:\s*([^;}]+)", block))


def _resolve(tokens):
    out = {}
    for k, v in tokens.items():
        seen = 0
        while (m := re.fullmatch(r"var\(--([a-z0-9-]+)\)", v.strip())) and seen < 10:
            v, seen = tokens[m.group(1)], seen + 1
        out[k] = v.strip().lower()
    return out


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def theme_modes(path=THEME):
    """{'light': {...}, 'dark': {...}, 'auto': {...}} with var() aliases resolved. 'dark' and 'auto'
    inherit anything they do not override from light, as the cascade does."""
    css = _read(path)
    light = _decls(re.search(r":root\s*{(.*?)}", css, re.S).group(1))
    dark = _decls(re.search(r'html\[data-theme="dark"\]\s*{(.*?)}', css, re.S).group(1))
    auto = _decls(re.search(r"@media \(prefers-color-scheme: dark\)\s*{\s*[^{]+{(.*?)}", css, re.S).group(1))
    return {"light": _resolve(light), "dark": _resolve({**light, **dark}), "auto": _resolve({**light, **auto}),
            "_raw": {"light": light, "dark": dark, "auto": auto}}


def root_block(modes=None):
    dark = (modes or theme_modes())["dark"]
    decl = ";".join(f"--{k}:{dark[k]}" for k in REPORT_TOKENS)
    decl += ";" + ";".join(f"--{k}:{v}" for k, v in REPORT_LOCAL.items())
    return MARK + "\n:root{" + decl + "}"


ROOT_RE = re.compile(r"(?:/\* colour tokens:[^*]*\*/\n)?:root\{[^}]*\}")


def report_root(page):
    return _decls(ROOT_RE.search(page).group(0))


def main(argv):
    page = _read(REPORT)
    want = root_block()
    have = ROOT_RE.search(page).group(0)
    if have == want:
        print("report :root is in sync with css/theme.css")
        return 0
    if "--write" in argv:
        with open(REPORT, "w", encoding="utf-8") as fh:
            fh.write(page.replace(have, want, 1))
        print("report :root rewritten from css/theme.css")
        return 0
    print("report :root is stale; run with --write", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
