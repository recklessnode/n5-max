# N5 Lab brand

**Brand source of truth: [`recklessnode/reckless-brand`](https://github.com/recklessnode/reckless-brand) (private).** The Reckless Systems family's tokens, fonts, logos, brand book and design language live there, one home for every product (Ronald, 2026-11-30: pointer, not a copy). This site follows it at commit `22a63d01` (`main`, 2026-11-30; the repo has no release tag yet: pin to a tag once one exists). Its `design-language/n5-site-BRAND.md` and `n5-site-DESIGN.md` are snapshots of this file and `DESIGN.md`; when the two disagree, reconcile in `reckless-brand` first (`design-language/RECONCILIATION.md`), then sync here with its `scripts/sync-tokens.sh`. This file keeps only what is specific to the N5 Lab site.

The N5 Lab / N5 MAX site identity. Colour source of truth: `css/theme.css`; palette detail and the report sync rules: `DESIGN.md`. Light and dark themes for every token.

## Type system

- **Ubuntu**: Body, UI, captions, buttons, table text. Weights 300 (ledes only, ≥ 16 px), 400, 400 italic (source notes), 500 (UI, sub-heads), 700 (strong, company headings).
- **Orbitron**: N5 Lab only: hero titles, section heads, eyebrows. Sparingly; weights 500 / 600 / 700. Never paragraphs, tables, buttons or numbers.
- **Intel One Mono**: Every measured number, chips, axis ticks, case IDs, SN labels, timestamps, dates, phone numbers, code. Numbers never appear in the body sans. Use `font-variant-numeric: tabular-nums`.

All faces are self-hosted under `fonts/`; no third-party font requests.

## Site skin (2026-11): Reckless Systems

The live results site and the final report now wear the **Reckless Systems** palette (brand book §5): charcoal `#2B2B2B` / `#E6E6E6` ink, muted orange `#B66A32` accent (`#9C5626` as small text, `#D08A55` on dark), gray `#6B6B6B` / `#A3A3A3`, page `#FFFFFF` / `#1C1C1C`. Typography is unchanged (Reckless mirrors N5). The data-series palette below is unchanged and still means layout on every chart.

The values live in the `--brand-*` brand layer of `css/theme.css`. The N5 Lab stone/teal chrome tokens in the tables below are kept as an alternate skin: to switch back (or to Bynoe Industries teal), replace the `--brand-*` block values; see `DESIGN.md` "Palette".

## Identity: N5 Lab · N5 MAX site

Product and lab identity for the Minisforum N5 MAX benchmark site and final report. Technical, measured, a little board-lab. Colour encodes data, not decoration.

Source of truth: `css/theme.css`. Generic names map to theme tokens: `--color-text` = `--ink`, `--color-secondary` = `--raidz1`, `--color-tertiary` = `--muted`, `--color-link` = `--link`.

### Principles

- **Measured data only.** Charts show measured values from sealed results. No nameplate, vendor-spec or assumed values drawn as if they were results; a vendor number may appear only as a labelled reference (gold `--series-vendor`, “Minisforum reports”).
- **Label what is not final.** Anything unsealed carries a DEMO or PROVISIONAL chip, in words, never colour alone.
- **One visual system.** One shared effect and chart system across pages: same card chrome, same tick face, same series colours. No one-off visuals.
- **Engaging, not distracting.** Motion and washes support reading; all motion stops under `prefers-reduced-motion`.
- **Designed charts.** Creative, designed charts (compass, slope, dumbbell, heat strip) rather than spreadsheet defaults.
- **Colour means layout.** RAID10 orange, RAIDZ1 teal, RAIDZ2 deep/pale teal, btrfs violet, mdadm blue, vendor gold, controls gray, on every page and chart.

### Colour tokens · light

| Token | Hex | RGB | Role | vs bg | vs surface | Grade |
|---|---|---|---|---|---|---|
| `--color-bg` | `#F4F1EC` | 244, 241, 236 | Page / paper background | – | – | surface |
| `--color-surface` | `#FFFFFF` | 255, 255, 255 | Cards, panels, signature blocks, chart wells | 1.13:1 | – | surface |
| `--color-border` | `#D9D4CB` | 217, 212, 203 | Hairlines, card borders, table rules (non-text) | 1.31:1 | 1.48:1 | non-text |
| `--color-text` | `#1A1917` | 26, 25, 23 | Base / primary text | 15.59:1 | 17.57:1 | AAA |
| `--color-secondary` | `#1FA6A0` | 31, 166, 160 | Secondary accent: rules, markers, large headings, chart emphasis | 2.66:1 | 2.99:1 | fill only |
| `--color-secondary-text` | `#0F766E` | 15, 118, 110 | Secondary colour when set as small text (eyebrows, role lines) | 4.86:1 | 5.47:1 | AA |
| `--color-tertiary` | `#6B665E` | 107, 102, 94 | Tertiary gray: captions, metadata, dates, placeholders | 5.06:1 | 5.70:1 | AA |
| `--color-link` | `#0F766E` | 15, 118, 110 | Links (underlined) | 4.86:1 | 5.47:1 | AA |
| `--color-on-secondary` | `#FFFFFF` | 255, 255, 255 | Label colour on a filled secondary button | 5.47:1 (label on fill) | – | AA |
| `--color-button` | `#0F766E` | 15, 118, 110 | Filled button background | 5.47:1 (label on fill) | – | AA |

### Colour tokens · dark

| Token | Hex | RGB | Role | vs bg | vs surface | Grade |
|---|---|---|---|---|---|---|
| `--color-bg` | `#0E1114` | 14, 17, 20 | Page / paper background | – | – | surface |
| `--color-surface` | `#151A1F` | 21, 26, 31 | Cards, panels, signature blocks, chart wells | 1.08:1 | – | surface |
| `--color-border` | `#2A343C` | 42, 52, 60 | Hairlines, card borders, table rules (non-text) | 1.49:1 | 1.38:1 | non-text |
| `--color-text` | `#D6DDE3` | 214, 221, 227 | Base / primary text | 13.81:1 | 12.77:1 | AAA |
| `--color-secondary` | `#2DD4BF` | 45, 212, 191 | Secondary accent: rules, markers, large headings, chart emphasis | 10.17:1 | 9.41:1 | AAA |
| `--color-secondary-text` | `#2DD4BF` | 45, 212, 191 | Secondary colour when set as small text (eyebrows, role lines) | 10.17:1 | 9.41:1 | AAA |
| `--color-tertiary` | `#7A8792` | 122, 135, 146 | Tertiary gray: captions, metadata, dates, placeholders | 5.15:1 | 4.76:1 | AA |
| `--color-link` | `#2DD4BF` | 45, 212, 191 | Links (underlined) | 10.17:1 | 9.41:1 | AAA |
| `--color-on-secondary` | `#0E1114` | 14, 17, 20 | Label colour on a filled secondary button | 10.17:1 (label on fill) | – | AAA |
| `--color-button` | `#2DD4BF` | 45, 212, 191 | Filled button background | 10.17:1 (label on fill) | – | AAA |

### Data-series palette

Light values are darker members of each dark hue so series labels clear AA on stone. `raid10` and `raidz1` are fill colours on light: pair every mark with a text label in ink.

| Brand token | theme.css | Light | on `#f4f1ec` | Dark | on `#0e1114` | Role |
|---|---|---|---|---|---|---|
| `--series-raid10` | `--raid10` | `#E86A2B` | 2.86:1 | `#E86A2B` | 5.89:1 | RAID10 (ZFS mirror) |
| `--series-raidz1` | `--raidz1` | `#1FA6A0` | 2.66:1 | `#2DD4BF` | 10.17:1 | RAIDZ1 (recommended default) |
| `--series-raidz2` | `--raidz2` | `#115E59` | 6.73:1 | `#7EE8D6` | 12.99:1 | RAIDZ2 |
| `--series-btrfs` | `--btrfs` | `#7C3AED` | 5.06:1 | `#A78BFA` | 6.96:1 | btrfs raid5 / raid6 / raid10 |
| `--series-mdadm` | `--mdadm` | `#1D4ED8` | 5.95:1 | `#60A5FA` | 7.45:1 | mdadm raid5 / raid6 / raid10 |
| `--series-vendor` | `--vendor` | `#7A5F00` | 5.38:1 | `#FACC15` | 12.37:1 | Vendor-reported reference values |
| `--series-control` | `--control` | `#5B6470` | 5.32:1 | `#8B949E` | 6.16:1 | Controls, single-drive baselines |
| `--series-alt` | `--series-alt` | `#BE185D` | 5.36:1 | `#F472B6` | 7.15:1 | One extra series when a chart needs it |
| `--series-grid` | `--grid` | `#E4DFD6` | 1.18:1 | `#262E36` | 1.38:1 | Gridlines, section rules (non-text) |
| `--series-demo-chip` | `--demo-chip` | `#B45309` | 4.46:1 | `#FBBF24` | 11.34:1 | DEMO / provisional chip text |

### Typography scale

| Style | Face | Weight | Size / line height | Tracking | Case | Use |
|---|---|---|---|---|---|---|
| Display / H1 | Orbitron | 700 | 40px / 1.15 | 0.02em | – | Hero title. One per page. |
| H2 section head | Orbitron | 600 | 26px / 1.25 | 0.02em | – | Section heads. |
| Eyebrow | Orbitron | 500 | 12px / 1.3 | 0.18em | UPPER | Kicker above a title, in secondary. |
| H3 / card title | Ubuntu | 500 | 19px / 1.35 | 0 | – | Card and chart titles. Not Orbitron: keep the display face rare. |
| Body | Ubuntu | 400 | 16px / 1.6 | 0 | – | Prose, explanations. 60–78 characters per line. |
| Body small / UI | Ubuntu | 400 | 14px / 1.5 | 0 | – | Nav, buttons (500), table text. |
| Caption | Ubuntu | 400 | 13px / 1.45 | 0 | – | Figcaptions, in tertiary. Italic 400 for source notes. |
| Numeral hero | Intel One Mono | 700 | 32px / 1.1 | -0.01em | – | KPI values. tabular-nums. |
| Numeral inline | Intel One Mono | 400 | 0.92em / 1.6 | 0 | – | Every measured number inside prose. |
| Chip / case ID | Intel One Mono | 500 | 12px / 1.0 | 0.02em | – | Case IDs, SN labels, timestamps, DEMO chips. |
| Axis tick | Intel One Mono | 400 | 11px / 1.0 | 0 | – | Chart ticks and data labels. |

### Usage: do and don’t

| Do | Don’t |
|---|---|
| Set every measured number in Intel One Mono. | Set numbers in the body sans. |
| Keep a layout’s colour on every chart: RAIDZ1 always teal, btrfs always violet. | Recolour series per chart, or reuse a layout colour for something else. |
| Chart measured values only; mark anything unsealed with a DEMO / PROVISIONAL chip. | Draw a nameplate or assumed value (e.g. a link’s rated GB/s) as if it were a result. |
| Use Orbitron for the hero title, section heads and eyebrows only. | Set paragraphs, table cells, buttons or numbers in Orbitron. |

### Sample compositions

Rendered in light and dark in the full brand book (HTML/PDF, kept outside this repo): lab email signature with a logo placeholder, buttons and links, report header, and a chart card drawn from measured final-report values with the fixed series colours.

### CSS custom properties

For material outside the site (slides, social cards, documents). Pages on the site use the `theme.css` token names directly.

```css
/* N5 Lab · N5 MAX site: brand tokens. Fonts: self-host Ubuntu, Intel One Mono, Orbitron (no third-party font requests). */
[data-brand="n5"] {
  --font-body: "Ubuntu", ui-sans-serif, system-ui, sans-serif;
  --font-heading: "Orbitron", "Ubuntu", ui-sans-serif, sans-serif;
  --display: "Orbitron", "Ubuntu", ui-sans-serif, sans-serif;
  --font-mono: "Intel One Mono", ui-monospace, SFMono-Regular, Menlo, monospace;
}
[data-brand="n5"],
[data-brand="n5"][data-theme="light"] {
  color-scheme: light;
  --color-bg: #f4f1ec;
  --color-surface: #ffffff;
  --color-border: #d9d4cb;
  --color-text: #1a1917;
  --color-secondary: #1FA6A0;
  --color-secondary-text: #0f766e;
  --color-tertiary: #6b665e;
  --color-link: #0f766e;
  --color-on-secondary: #ffffff;
  --color-button: #0f766e;
  --series-raid10: #E86A2B;
  --series-raidz1: #1FA6A0;
  --series-raidz2: #115e59;
  --series-btrfs: #7c3aed;
  --series-mdadm: #1d4ed8;
  --series-vendor: #7a5f00;
  --series-control: #5b6470;
  --series-alt: #be185d;
  --series-grid: #e4dfd6;
  --series-demo-chip: #b45309;
}
[data-brand="n5"][data-theme="dark"] {
  color-scheme: dark;
  --color-bg: #0e1114;
  --color-surface: #151a1f;
  --color-border: #2a343c;
  --color-text: #d6dde3;
  --color-secondary: #2dd4bf;
  --color-secondary-text: #2dd4bf;
  --color-tertiary: #7a8792;
  --color-link: #2dd4bf;
  --color-on-secondary: #0e1114;
  --color-button: #2dd4bf;
  --series-raid10: #E86A2B;
  --series-raidz1: #2dd4bf;
  --series-raidz2: #7ee8d6;
  --series-btrfs: #a78bfa;
  --series-mdadm: #60a5fa;
  --series-vendor: #facc15;
  --series-control: #8b949e;
  --series-alt: #f472b6;
  --series-grid: #262e36;
  --series-demo-chip: #fbbf24;
}
@media (prefers-color-scheme: dark) {
  [data-brand="n5"]:not([data-theme]) {
    color-scheme: dark;
    --color-bg: #0e1114;
    --color-surface: #151a1f;
    --color-border: #2a343c;
    --color-text: #d6dde3;
    --color-secondary: #2dd4bf;
    --color-secondary-text: #2dd4bf;
    --color-tertiary: #7a8792;
    --color-link: #2dd4bf;
    --color-on-secondary: #0e1114;
    --color-button: #2dd4bf;
    --series-raid10: #E86A2B;
    --series-raidz1: #2dd4bf;
    --series-raidz2: #7ee8d6;
    --series-btrfs: #a78bfa;
    --series-mdadm: #60a5fa;
    --series-vendor: #facc15;
    --series-control: #8b949e;
    --series-alt: #f472b6;
    --series-grid: #262e36;
    --series-demo-chip: #fbbf24;
  }
}
```
