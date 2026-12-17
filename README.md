# N5 MAX — public report site

Public face for **Minisforum N5 MAX** local-AI NAS benchmark reporting (storage layouts + AI destination story).

- **Live site:** https://recklessnode.github.io/n5-max/
- **Experiments:** run 2026-09-08 to 2026-12-04: five NVMe drives (ZFS, btrfs, mdadm, local AI, drive failure and rebuild), five SATA hard drives, and 10GbE (iperf3 plus NFS, rsync and scp file copies).
- **Final report:** [`/report/`](https://recklessnode.github.io/n5-max/report/) (self-contained HTML + [PDF](https://recklessnode.github.io/n5-max/report/N5-MAX-final-report.pdf) + chart SVG/PNG under `report/charts/`).
- **Source of truth:** reviewed result artifacts promoted from a private lab notebook. This repo holds **allowlisted site content only** (HTML/CSS/JS/media). Harness, raw campaign logs, and lab docs are not published here.

## What you will find

- Results organised by use case (local AI and RAG, AI + VM server, media archive, bulk storage on the hard drives, models larger than memory), each with a recommended configuration backed by sealed figures, a recommended two-pool build, a read-only layout explorer, the hardware configuration with rated speeds, a competitive analysis against published benchmarks of other 128 GB machines, and a short list of limits
- **Campaign matrix** at [`/matrix/`](https://recklessnode.github.io/n5-max/matrix/): run status and timestamps only, not results
- An M.2 telemetry visualisation: playback of early stage-1 runs and synthetic **DEMO** data, not results
- Media approved for public Pages (no full drive serials)

## How the results page is built

`index.html` is generated, not hand-edited: `python3 scripts/site/build.py` reads `data/sealed-metrics.json`
(our measurements), `data/external.json` (rated specs and other publications' benchmark figures, each with its
source URL, not verified by us) and `data/page-stamp.json` (build date and Bitcoin block height), and writes the page. Every figure is a lookup that names its source key (hover a number to see it), and the
charts are fed from the same lookups. `python3 scripts/site/test_site.py` checks that every number and chart
point resolves to the data, that the layout explorer only offers tested configurations, and (in headless
Chrome) that no chart value can be changed from the page. The same checks run in `.github/workflows/site-checks.yml`.

## Promoting updates

Reviewed site content is promoted into this repository’s root (so GitHub Pages serves `/`). A Publisher reviews each promote PR before merge.

## License / citation

Cite the final report. Non-steady and unverified figures are labelled where they appear; figures whose repeat runs disagreed are not published. Items listed under “Limits” have no sealed data.
