# Design notes — N5 MAX RAID10 vs RAIDZ1

## Direction

Elevate the Claude artifact screenshot language into a **light editorial** report: soft stone field, ink type, generous whitespace, and a clear dual-color identity for the two layouts.

## Palette

**Design language: Reckless Systems** (brand book §5). Charcoal ink, one muted Bitcoin orange accent, a neutral tertiary gray, light and dark. Layout colours stay exactly as they were and only ever appear in data.

One palette, declared once in `css/theme.css`, in three layers:

1. **Brand layer** (`--brand-*`): the Reckless Systems values, per mode. This is the only place brand colour lives. **To re-skin the site** (Bynoe Industries teal, the N5 Lab stone/teal skin in `BRAND.md`, or a future theme), replace the `--brand-*` values in the three mode blocks and nothing else; the semantic layer and every page follow.
2. **Data layer** (`--raid10`, `--raidz1`, …, `--model-*`, status, heat): fixed meaning, never swapped with the brand.
3. **Semantic layer** (`--bg`, `--ink`, `--accent`, `--link`, `--chart-*`, …): declared once in `:root` as `var(--brand-*)`. Pages, charts and the report only name semantic or data tokens.

Mode blocks: `:root` (light), `html[data-theme="dark"]`, and the `prefers-color-scheme: dark` block (which must equal the explicit dark block; `scripts/site/test_site.py` checks it). Contrast ratios are WCAG 2.x against that theme's `--bg` (`#ffffff` light, `#1c1c1c` dark). AA needs 4.5:1 for body text, 3:1 for large text (≥ 24 px, or ≥ 18.7 px bold) and for non-text marks.

| Token | Light | on light bg | Dark | on dark bg | Role |
|---|---|---|---|---|---|
| `--bg` | `#ffffff` | – | `#1c1c1c` | – | Page field |
| `--bg-elevated` | `#f6f6f6` | 1.08 | `#212121` | 1.06 | Alternate bands, table heads, wells |
| `--surface` | `#ffffff` | 1.00 | `#262626` | 1.13 | Cards, chart wells, tables |
| `--ink` | `#2b2b2b` | 14.16 | `#e6e6e6` | 13.65 | Primary text |
| `--ink-soft` | `#444444` | 9.74 | `#cfcfcf` | 10.94 | Ledes, strong secondary text |
| `--muted` | `#6b6b6b` | 5.33 | `#a3a3a3` | 6.76 | Captions, metadata, axis titles |
| `--faint` | `#9a9a9a` | 2.81 | `#6e6e6e` | 3.34 | Decoration / disabled only (never text) |
| `--border` | `#e0e0e0` | 1.32 | `#3a3a3a` | 1.50 | Card and table borders |
| `--border-subtle` | `#ebebeb` | 1.19 | `#303030` | 1.29 | Hairlines inside cards |
| `--grid` | `#ebebeb` | 1.19 | `#333333` | 1.35 | Chart gridlines (non-text) |
| `--accent` | `#b66a32` | 4.12 | `#d08a55` | 6.04 | Brand accent: rules, markers, filled marks, large text |
| `--accent-text` | `#9c5626` | 5.57 | `#d08a55` | 6.04 | Accent as small text: eyebrows, kickers |
| `--link` | `#9c5626` | 5.57 | `#d08a55` | 6.04 | Links (underlined) |
| `--chart-1` | `#b66a32` | 4.12 | `#d08a55` | 6.04 | Emphasised non-layout series |
| `--chart-2` | `#808080` | 3.95 | `#bdbdbd` | 9.07 | Second non-layout series |
| `--chart-3` | `#444444` | 9.74 | `#e6e6e6` | 13.65 | Third non-layout series |
| `--ai-hip` | `#b66a32` | 4.12 | `#d08a55` | 6.04 | AI backend: HIP (= chart-1) |
| `--ai-vulkan` | `#808080` | 3.95 | `#bdbdbd` | 9.07 | AI backend: Vulkan (= chart-2) |
| `--model-1` | `#a16207` | 4.92 | `#f5c9a3` | 11.17 | Model: gpt-oss-20b |
| `--model-2` | `#4d7c0f` | 4.99 | `#a3e635` | 11.30 | Model: gpt-oss-120b |
| `--model-3` | `#2b2b2b` | 14.16 | `#e6e6e6` | 13.65 | Model: Gemma 4 26B |
| `--model-4` | `#0369a1` | 5.93 | `#7dd3fc` | 10.22 | Model: Qwen3.5-122B |
| `--model-5` | `#9f1239` | 8.02 | `#fca5a5` | 8.98 | Model: Qwen3.8-27B (report) |
| `--raid10` | `#e86a2b` | 3.22 | `#e86a2b` | 5.30 | RAID10 (ZFS mirror) |
| `--raidz1` | `#1fa6a0` | 2.99 | `#2dd4bf` | 9.16 | RAIDZ1 |
| `--raidz2` | `#115e59` | 7.58 | `#7ee8d6` | 11.69 | RAIDZ2 |
| `--btrfs` | `#7c3aed` | 5.70 | `#a78bfa` | 6.26 | btrfs raid5/6/10 |
| `--mdadm` | `#1d4ed8` | 6.70 | `#60a5fa` | 6.70 | mdadm raid5/6/10 |
| `--vendor` | `#7a5f00` | 6.06 | `#facc15` | 11.13 | Vendor-reported reference |
| `--control` | `#5b6470` | 6.00 | `#8b949e` | 5.54 | Controls, single-drive baselines |
| `--series-alt` | `#be185d` | 6.04 | `#f472b6` | 6.43 | One extra series |
| `--demo-chip` | `#9a4708` | 6.40 | `#fbbf24` | 10.21 | DEMO / provisional chip text |

### Rules

- **Layouts keep their colour everywhere.** RAID10 orange, RAIDZ1 teal, RAIDZ2 pale/deep teal, btrfs violet, mdadm blue, vendor gold, controls gray. A colour never changes meaning between charts.
- **Series text must clear AA.** `--btrfs`, `--mdadm`, `--vendor`, `--raidz2`, `--control`, `--series-alt` and `--link` are ≥ 4.5:1 in both themes (test-enforced). Their light values are darker members of the same hue family as the dark originals.
- **`--raid10` and `--raidz1` are fill colours on light.** At 3.22 and 2.99 on white they fail AA for small text: in light mode use them for bars, rules, dots and large display numerals only, and set small labels in `--ink` / `--muted` next to the mark. On dark they pass (5.89 and 10.17).
- **`--faint` is never body text** (2.81 / 3.34). Use it for disabled states, gridline labels you can afford to lose, and decoration.
- **`--grid`, `--border*` are non-text.** They separate; they never carry meaning on their own.
- **DEMO / provisional** uses `--demo-chip` on `--demo-bg`, always with the word, never colour alone. Light `--demo-chip` is `#9a4708` (6.40 on white, 5.93 on `--bg-elevated`, 5.6 on its own tint); it was `#b45309` at 4.46:1 on the old stone page.
- **Accent discipline.** `--accent` once or twice per view: the 40 px rule over each section head, the recommendation card's left rule, the hero eyebrow, the brand mark. Small accent text uses `--accent-text` (`#9c5626` light, 5.57:1), never `#b66a32`.
- **Chrome never uses layout colours.** Teal, orange-red, violet, blue and gold mean RAIDZ1, RAID10, btrfs, mdadm and vendor; nav, links, chips, cards and headings use only the brand layer.
- **Non-layout series** (metrics, AI backends) use `--chart-1` (copper: the series the recommendation rests on), `--chart-2`, `--chart-3` (neutrals). AI models use `--model-1…5`, the same model → colour mapping on the site and in the report. No AI chart reuses a storage-layout colour for a backend or model any more (the one exception is the report's layout panel in *Cold model load*, which really is btrfs vs ZFS).
- **Charts name tokens, not hex.** `scripts/site/build.py` emits token names (`"--chart-1"`); `js/results-charts.js` resolves them against the current theme and re-renders on a Light/Dark flip.

### The final report

`report/index.html` is a single self-contained file (it is also the PDF print source), so it cannot link `theme.css`. Its `:root` is generated from the theme's **dark** values under the **same token names** by `scripts/site/report_tokens.py --write`, and `TestPalette` in `test_site.py` fails if:

- any inlined token differs from `theme.css` dark,
- the report defines a colour token `theme.css` does not have,
- any literal colour in the report's chart SVGs is not a `theme.css` colour (or the report text ramp below),
- the report uses a `var(--…)` it does not define.

Report text ramp (report-scoped on purpose, baked into every chart SVG; Reckless neutrals):

| Token | Hex | on bg | on surface | Role |
|---|---|---|---|---|
| `--report-ink` | `#e6e6e6` | 13.65 (on `#1c1c1c`) | 12.13 (on `#262626`) | Report body text, chart titles |
| `--report-muted` | `#a3a3a3` | 6.76 | 6.00 | Captions, axis ticks |
| `--report-faint` | `#909090` | 5.34 | 4.74 | Footnotes, leader lines, footer (AA; was `#5f6a73` at 3.16:1) |

Changing a series colour means: edit `theme.css` (all three blocks), re-render the report's charts, then run `report_tokens.py --write` and the tests.

The report's chart SVGs were moved onto this palette (2026-11) by literal colour substitution only: page/surface/grid/text ramp to the Reckless dark neutrals, and the four AI figures re-keyed (HIP `--chart-1`, Vulkan `--chart-2`, models `--model-*`, the long-context reference panel's btrfs line to `--btrfs` and ext4 to `--control`). No text, number or geometry changed. The report chrome (kicker, h3, verdict rule, TOC hover, finding numerals, the short rule on each h2) uses `--accent`. `report/N5-MAX-final-report.pdf` and `report/charts/*.png` are not regenerated by this and still show the previous palette.

## Typography

- **Ubuntu** — body / UI / captions (site go-to sans). Self-hosted woff2 under `fonts/ubuntu/` (Ubuntu Font Licence 1.0; see `LICENCE.txt`).
- **Orbitron** — display / tech: hero titles, section heads, eyebrows where a board-lab tone helps (don’t paint everything Orbitron). Self-hosted woff2 under `fonts/orbitron/` (SIL OFL; see `OFL.txt`).
- **Intel One Mono** — measured / provisional numerals, chips, axis ticks, amplification bars, `code`/`pre`/`kbd`, case IDs, SN/seat labels, Matrix timestamps, telemetry readouts. Self-hosted woff2 under `fonts/intel-one-mono/` (SIL Open Font License; see `OFL.txt` there). Numbers never share the UI sans.

Brand rules (type, light/dark tokens, usage, do/don't): `BRAND.md`.

All three faces are declared once, in `css/theme.css`, and every page loads `theme.css`. No page requests fonts from a third party (`scripts/site/test_site.py` enforces this).

## Structure

1. Sticky minimal section nav (optional aid; not a product chrome).
2. Hero: eyebrow → colorized title → subtitle → mono chips → provisional badge → four metric cards with winner-colored top rules.
3. Narrative sections in scroll order matching the artifact: Tradeoff → Platform/PCIe → Throughput & IOPS → Physical rail → Compression → Ablation → Baseline → Verdict dual cards → Provenance.
4. Charts use Chart.js grouped bars with the theme series colours (orange/teal, violet btrfs, blue mdadm; algo colours for compression). Write amp is a custom CSS bar with a dashed **1×** reference — more tactile than a third chart type.
5. Verdict is two peer cards (not a single winner) — “pick by workload.”

## Motion

Subtle fade/translate on scroll via `.reveal`. Fully disabled under `prefers-reduced-motion`. Chart animation follows the same preference.

## Constraints honored

- Exact numbers only from reviewed campaign artifacts (no invented figures).
- No invented AI inference benchmarks; “AI” only as Ryzen AI MAX+ platform name.
- Works at ~1280px; stacks cleanly below 960 / 640.
- Badge: provisional / under review until Protocol B seal.


## Themes (light + dark)

Shared tokens live in `css/theme.css`. Toggle in `js/theme.js` (localStorage key `n5-theme`).

| Mode | Source of truth | Feel |
|------|-----------------|------|
| **Light** | Reckless Systems light (`:root`) | White `#ffffff` page, `#f6f6f6` bands, charcoal `#2b2b2b` ink, copper `#b66a32` accent |
| **Dark** | Reckless Systems dark (`[data-theme="dark"]`) | `#1c1c1c` field, `#262626` cards, `#e6e6e6` ink, copper `#d08a55` accent |

- RAID10 orange (`#E86A2B`) and RAIDZ1 teal stay in both modes as data (teal brightens to `#2dd4bf` in dark).
- Include `theme.css` before page CSS; run `theme.js` early in `<head>` (not deferred) to avoid flash.
- Lab aliases (`--bg-panel`, `--text`, `--teal`, …) map onto the shared tokens so `telemetry-viz` keeps its look in dark and gains a working light mode.
- Shared chrome: provisional banner + `.site-nav` + Light/Dark toggle on Story, Matrix, and M.2 lab.
- Default when unset: `prefers-color-scheme`, then light.

## 2026-09-18 sealed rearrange

- IA: Overview / Compare / Recipes / Method / Matrix / AI provisional.
- Charts: static SVG under `media/charts/` + Chart.js radar/small-multiples from `data/sealed-metrics.json`.
- Dual answer: btrfs-raid5 fastest measured · raidz1 recommended default.
- HOLD mdadm 8× claim; `story_sealed` remains false; provisional banner stays.
- Design Exploration: composition pass welcome on the PR branch.

## Composition pass (Design Exploration, 2026-09-18)

- Figcaptions stay **Ubuntu** (editorial); measured digits / IDs / axis ticks use **Intel One Mono**.
- Dual-answer cards: equal visual weight; tabular nums on the big metrics.
- Chart mosaic: consistent card chrome; dark theme dims matplotlib SVG wells (light fills) instead of flashing white.
- Chart.js defaults pointed at self-hosted `"Intel One Mono"` for ticks; titles remain Ubuntu.
- No number changes — sealed JSON / SVG payloads untouched.


## Interactive compare v2 (2026-09-18)

- Sealed pages do not load `app.js`; `sealed.css` overrides `.reveal` to visible so sections are not blank.
- Compare: dual picker + metric weight sliders + cold-default filter from `sealed-metrics.json` (`js/interactive-compare.js`).
- Recipes: RAG + AI/VM(+SATA HDD RAIDZ2 capacity tier, measured 2026-11-28) + By OS/NAS stack; write-hole flagged not crash-injected.
- SuperGrok second-pass prompt stays lab-only (not linked from public Follow; Pages would ship the whole tree).

## Chart lightbox (2026-09-18)

- Sealed index: click Chart.js canvases (`chart-radar`, `chart-smallmultiples`, `ix-radar`, `.chart-panel canvas`) or SVG/PNG inside `.chart-card` to open a near-fullscreen lightbox.
- Implementation: `js/chart-lightbox.js` + rules in `css/sealed.css`. Canvas snapshots via Chart.js `toBase64Image` / `canvas.toDataURL` (original chart untouched). Static figures reuse `src` + figcaption title.
- Dismiss: ESC or backdrop click; `role=dialog` / `aria-modal` with focus restore. Theme tokens follow `theme.css` / `data-theme`.


## 2026-11 Reckless Systems revamp (results page + report)

- **Nav.** 60 px sticky bar, translucent page colour, 1 px border. Brand mark: a copper square with a charcoal offset (the Reckless accent-over-charcoal gesture) and the Orbitron wordmark. Links Ubuntu 500 14 px in `--muted`; hover lifts to `--ink` with a 2 px copper underline. Light/Dark is a squared segmented control; the pressed state is a charcoal fill. Under 640 px the links drop to a second, scrolling row.
- **Hero.** A faint 32 px engineering grid (in `--line`) fading out from the top right, no colour wash. Eyebrow in Intel One Mono caps with a copper lead rule (it carries spec numbers, so not Orbitron). Orbitron 700 title, Ubuntu 300 lede, chips below.
- **Chips.** Intel One Mono, 6 px radius, words not colour alone: final = copper, pending = `--demo-chip`, PROVISIONAL = `--bad`, non-steady = hatched `--demo-chip`.
- **Sections.** 72 px vertical rhythm on a 4/8 px spacing scale (`--space-1…8`). Every h2 gets a 40 × 2 px copper rule; use-case kickers are Orbitron eyebrows in `--accent-text`.
- **Cards and charts.** 10 px radius, 1 px `--border`, soft shadow. The recommendation card carries a 4 px copper left rule (amber `--warn` for "no recommendation"). Chart captions are the card title (Ubuntu 500) over a hairline.
- **Tables.** Small-caps-style uppercase header on `--bg-elevated`, 1 px subtle row rules, row hover, mono numerals.
- **Charts.** Value-axis ticks in Intel One Mono, gridlines `--grid`, 3 px bar radius, series from tokens (see Rules).
- **Footer.** `--bg-elevated` band with a 120 px copper rule.
