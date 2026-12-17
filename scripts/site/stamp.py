#!/usr/bin/env python3
"""Stamp data/page-stamp.json with the UTC date and the current Bitcoin block height.

Run once when the page is regenerated for publication; build.py and report_hdd.py read the stamp, so their --check
stays deterministic. The height comes from a public API (mempool.space); the request carries no identifying data.

Usage: python3 scripts/site/stamp.py [--height N]   (--height skips the network call)
"""
import datetime
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(__file__))
import data as D  # noqa: E402

URL = "https://mempool.space/api/blocks/tip/height"


def tip_height():
    req = urllib.request.Request(URL, headers={"User-Agent": "static-site-build"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return int(r.read().decode().strip())


def main(argv):
    height = int(argv[argv.index("--height") + 1]) if "--height" in argv else tip_height()
    stamp = {"generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"),
             "block_height": height, "block_height_source": URL}
    with open(D.SIBLINGS["page"], "w", encoding="utf-8") as fh:
        json.dump(stamp, fh, indent=2)
        fh.write("\n")
    print(f"stamped {stamp['generated_utc']} at block {height}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
