#!/usr/bin/env python3
"""Write the SATA hard-drive addendum (section 10) into report/index.html from data/sealed-metrics.json.

The final report of 2026-10-08 is a frozen print edition with typed figures. The addendum is not: every figure in it is
read from data/sealed-metrics.json (hdd_metadata, hdd_cold, zfs_stage12_*, hdd_tier) through the same resolver the
results page uses, between the markers <!-- hdd-addendum:start --> and <!-- hdd-addendum:end -->.

Usage: python3 scripts/site/report_hdd.py [--check]
  --check  fail if report/index.html differs from what this script would write (tests).
"""
import html
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
import data as D  # noqa: E402

REPORT = os.path.join(D.ROOT, "report", "index.html")
DATA = D.load()
START, END = "<!-- hdd-addendum:start -->", "<!-- hdd-addendum:end -->"
TOC_LINK = '<a href="#hdd">10 · SATA hard-drive tier and 10GbE</a>'
TOC_ANCHOR = '<a href="#appendix">A · Evidence tables</a>'

SEQR1, SEQR, SEQW = "STO-01_seq_read_1M_j1", "STO-01_seq_read_1M_j4", "STO-01_seq_write_1M_j4"
R4R, R4W, R16W, MIX, SYNC = ("STO-02_rand_read_4k_j4", "STO-02_rand_write_4k_j4", "STO-02_rand_write_16k_j4",
                             "STO-03_mixed_70r30w_16k_j4", "STO-04_sync_write_16k_j4")
NZ = {"stripe": "zfs_stage12_metadata[layout_full=stage2-raid0-full]",
      "raidz1": "zfs_stage12_metadata[layout_full=stage2-raidz1-full]",
      "raidz2": "zfs_stage12_metadata[layout_full=stage2-raidz2-full]"}
HM = {k: f"hdd_metadata[layout_full=hdd-{k}-metadata]" for k in NZ}
HC = {k: f"hdd_cold[layout_full=hdd-{k}-none]" for k in NZ}
RZ1C = "zfs_stage12_cold[layout_full=stage1-raidz1-full]"
LBL = {"stripe": "Stripe (control)", "raidz1": "RAIDZ1", "raidz2": "RAIDZ2"}
NVME, HDD = "#d08a55", "#bdbdbd"
RUNS = "HDD runs 2026-11-28 (primarycache=none and metadata), 2026-12-01 write-cache-off control, 2026-12-02 tuned dataset; NVMe stage-2 runs 2026-09-13-07.30 / 08.49 / 10.13"


def esc(s):
    return html.escape(str(s), quote=True)


def v(path):
    return D.resolve(DATA, path)


def f(path, kind, unit=""):
    t = D.fmt_number(v(path), kind)
    return t + (f" {unit}" if unit else "")


def rec(base, test):
    return v(f"{base}.tests.{test}")


def cell(base, test, field, kind):
    t = rec(base, test)
    out = f(f"{base}.tests.{test}.{field}", kind)
    if t.get("unverified"):
        out += ' <span class="ns">unverified</span>'
    elif t.get("steady") is False:
        out += ' <span class="ns">non-steady</span>'
    return out


def claim(base, test, field, kind, unit=""):
    t = rec(base, test)
    if not t.get("publishable"):
        raise SystemExit(f"{base}.{test} is not publishable and cannot back a claim")
    return f(f"{base}.tests.{test}.{field}", kind, unit)


def ratio(a, b):
    return D.fmt_number(D.derive(DATA, "ratio", [a, b])[0], "x") + "×"


def svg_chart():
    """Two panels: sequential GB/s (linear) and 4K random read IOPS (log). Same dark panel style as the report's figures."""
    W, H = 960, 380
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
           'aria-label="NVMe vs hard drives on the same 5-wide ZFS layouts">',
           f'<rect width="{W}" height="{H}" rx="14" fill="#262626"/>',
           '<text x="24" y="34" font-family="Orbitron, Ubuntu, sans-serif" font-size="17" font-weight="700" fill="#e6e6e6" '
           'letter-spacing="0.5">NVMe vs hard drives: the same suite, the same 5-wide layouts</text>',
           '<text x="24" y="56" font-family="Ubuntu, \'Segoe UI\', sans-serif" font-size="12.5" fill="#a3a3a3">'
           'primarycache=metadata, Protocol B sealed cases. Left: sequential 1M, four jobs (GB/s). Right: 4K random read (IOPS, log scale).</text>']
    panels = [(40, "Sequential read / write (GB/s)", False,
               [("read", SEQR, "bw_gbps"), ("write", SEQW, "bw_gbps")]),
              (500, "4K random read (IOPS, log)", True, [("4K read", R4R, "iops")])]
    top, bottom, pw = 90, 320, 420
    for x0, title, log, metrics in panels:
        out.append(f'<text x="{x0}" y="{top - 12}" font-family="Ubuntu, sans-serif" font-size="12.5" font-weight="600" fill="#e6e6e6">{esc(title)}</text>')
        vals = [v(f"{b}.tests.{t}.{fld}") for _, t, fld in metrics for lay in NZ for b in (NZ[lay], HM[lay])]
        vmax = max(vals)
        if log:
            lo, hi = 2, math.ceil(math.log10(vmax))
            scale = lambda x: (math.log10(max(x, 10 ** lo)) - lo) / (hi - lo)
            ticks = [10 ** e for e in range(lo, hi + 1)]
        else:
            hi = math.ceil(vmax)
            scale = lambda x: x / hi
            ticks = list(range(0, hi + 1, 2 if hi > 6 else 1))
        for tk in ticks:
            y = bottom - scale(tk) * (bottom - top)
            out.append(f'<line x1="{x0}" x2="{x0 + pw}" y1="{y:.1f}" y2="{y:.1f}" stroke="#333333" stroke-width="1"/>')
            lab = f"{tk:,}" if log else str(tk)
            out.append(f'<text x="{x0 - 6}" y="{y + 4:.1f}" font-family="Intel One Mono, monospace" font-size="10" fill="#a3a3a3" text-anchor="end">{lab}</text>')
        groups = list(NZ)
        gw = pw / len(groups)
        nbar = 2 * len(metrics)
        bw = min(22, (gw - 20) / nbar)
        for gi, lay in enumerate(groups):
            gx = x0 + gi * gw + (gw - nbar * bw) / 2
            i = 0
            for mname, test, fld in metrics:
                for tier, base, col in (("NVMe", NZ[lay], NVME), ("HDD", HM[lay], HDD)):
                    val = v(f"{base}.tests.{test}.{fld}")
                    h = scale(val) * (bottom - top)
                    op = "1" if mname in ("read", "4K read") else "0.55"
                    out.append(f'<rect x="{gx + i * bw:.1f}" y="{bottom - h:.1f}" width="{bw - 2:.1f}" height="{h:.1f}" fill="{col}" fill-opacity="{op}">'
                               f'<title>{esc(tier)} {esc(LBL[lay])} {esc(mname)}: {D.fmt_number(val, "iops" if fld == "iops" else "gbps")}</title></rect>')
                    i += 1
            out.append(f'<text x="{x0 + gi * gw + gw / 2:.1f}" y="{bottom + 18}" font-family="Ubuntu, sans-serif" font-size="11.5" fill="#e6e6e6" text-anchor="middle">{esc(LBL[lay])}</text>')
    lx = 40
    for lab, col, op in (("NVMe read", NVME, "1"), ("HDD read", HDD, "1"), ("NVMe write", NVME, "0.55"), ("HDD write", HDD, "0.55")):
        out.append(f'<rect x="{lx}" y="{H - 26}" width="12" height="12" fill="{col}" fill-opacity="{op}"/>'
                   f'<text x="{lx + 18}" y="{H - 16}" font-family="Ubuntu, sans-serif" font-size="11.5" fill="#e6e6e6">{lab}</text>')
        lx += 120
    out.append(f'<text x="{W - 24}" y="{H - 16}" font-family="Ubuntu, sans-serif" font-size="10.5" fill="#909090" text-anchor="end">Right panel: solid = 4K random read</text>')
    out.append("</svg>")
    return "".join(out)


def section():
    rows = []
    for lay in NZ:
        for tier, base in (("NVMe", NZ[lay]), ("HDD", HM[lay])):
            rows.append("<tr>" + "".join(f"<td>{c}</td>" for c in [
                f"<b>{LBL[lay]}</b>" if tier == "NVMe" else "", tier, f(base + ".usable_tib", "tib"),
                cell(base, SEQR1, "bw_gbps", "gbps"), cell(base, SEQR, "bw_gbps", "gbps"), cell(base, SEQW, "bw_gbps", "gbps"),
                cell(base, R4R, "iops", "iops"), cell(base, R4W, "iops", "iops"), cell(base, MIX, "iops", "iops"),
                cell(base, SYNC, "iops", "iops")]) + "</tr>")
    z1n, z1h, z2h, sth = NZ["raidz1"], HM["raidz1"], HM["raidz2"], HM["stripe"]
    t = "hdd_tier"
    return f"""{START}
<section id="hdd"><h2>10 · The SATA hard-drive tier, the write-cache control, and 10GbE</h2>
<p>Five Seagate ST28000NM000C 28 TB 7200 rpm drives behind the JMB58x controller ran the NVMe campaign's storage suite unchanged (same code, same 5-wide ZFS layouts, Protocol B) in a disposable test guest, with primarycache=none and primarycache=metadata. SMART before and after: all five drives passed. The comparison below uses the metadata pass because its NVMe cells are the same stage-2 cells the rest of the report quotes for that regime.</p>
<div class="callout good"><b class="t">Recommended build with every tested component</b>Two pools. <b>Hot tier:</b> NVMe ZFS RAIDZ1 5-wide ({f(RZ1C + '.usable_tib', 'tib', 'TiB')}) for models, the RAG index and active data, or RAID10 on the four x1 drives when VM sync IO matters more (section 7). <b>Capacity tier:</b> HDD ZFS RAIDZ2 5-wide ({f(z2h + '.usable_tib', 'tib', 'TiB')}, {claim(z2h, SEQR1, 'bw_gbps', 'gbps', 'GB/s')} single-stream reads, {claim(z2h, SEQW, 'bw_gbps', 'gbps', 'GB/s')} sustained writes) for media, backups and snapshot replicas of the hot tier, with ARC metadata caching left on. Nothing latency-sensitive on the hard drives.</div>
<figure class="chart" id="fig-tier-compare">{svg_chart()}</figure>
<table class="cmp"><thead><tr><th>Layout</th><th>Tier</th><th>TiB</th><th>Seq R 1M ×1</th><th>Seq R 1M ×4</th><th>Seq W 1M ×4</th><th>4K R IOPS</th><th>4K W IOPS</th><th>Mixed 70/30</th><th>Sync 16K</th></tr></thead><tbody>
{''.join(rows)}
</tbody></table>
<p class="small">GB/s unless marked. primarycache=metadata. {esc(RUNS)}.</p>
<h3>Findings</h3>
<ul>
<li><b>Random IO is the dividing line.</b> On RAIDZ1, NVMe does {ratio(z1n + '.tests.' + R4R + '.iops', z1h + '.tests.' + R4R + '.iops')} the hard drives' 4K random reads ({claim(z1n, R4R, 'iops', 'iops', 'IOPS')} vs {claim(z1h, R4R, 'iops', 'iops', 'IOPS')}) and {ratio(z1n + '.tests.' + R4W + '.iops', z1h + '.tests.' + R4W + '.iops')} the 4K random writes.</li>
<li><b>Sustained sequential writes are level on RAIDZ1.</b> After preconditioning, NVMe RAIDZ1 wrote {claim(z1n, SEQW, 'bw_gbps', 'gbps', 'GB/s')} and HDD RAIDZ1 {claim(z1h, SEQW, 'bw_gbps', 'gbps', 'GB/s')}: the post-cache NM790 falls to hard-drive speed (section 3, drive state). Bulk ingest loses little on the hard drives.</li>
<li><b>Capacity.</b> HDD RAIDZ1 holds {f(z1h + '.usable_tib', 'tib', 'TiB')}, {ratio(z1h + '.usable_tib', RZ1C + '.usable_tib')} the NVMe RAIDZ1; RAIDZ2 holds {f(z2h + '.usable_tib', 'tib', 'TiB')}.</li>
<li><b>Metadata caching matters on hard drives.</b> HDD RAIDZ2 4K random reads went from {claim(HC['raidz2'], R4R, 'iops', 'iops', 'IOPS')} (primarycache=none) to {claim(z2h, R4R, 'iops', 'iops', 'IOPS')} (metadata); 16K random writes from {claim(HC['raidz2'], R16W, 'iops', 'iops', 'IOPS')} to {claim(z2h, R16W, 'iops', 'iops', 'IOPS')}.</li>
<li><b>One stream reads faster than four on hard drives.</b> HDD RAIDZ1: {claim(z1h, SEQR1, 'bw_gbps', 'gbps', 'GB/s')} with one job, {claim(z1h, SEQR, 'bw_gbps', 'gbps', 'GB/s')} with four.</li>
<li><b>The controller is not the limit.</b> The best HDD figure, {claim(sth, SEQR1, 'bw_gbps', 'gbps', 'GB/s')} (stripe, one job), is under the Gen3 x2 uplink's {f(t + '.uplink_spec_gbps', 'gbps', 'GB/s')} line rate (a specification, not a measurement).</li>
<li><b>Network.</b> iperf3 on one 10G link at MTU 1500 reached {f('net_10gbe.headline.best_toward_n5_gbit_s', 'gbps', 'Gbit/s')} ({f('net_10gbe.headline.best_toward_n5_gbps', 'gbps', 'GB/s')}) toward the N5 MAX (PASS). HDD RAIDZ2 reads one stream at {claim(z2h, SEQR1, 'bw_gbps', 'gbps', 'GB/s')}, below it, so a hard-drive client is array-bound. The N5 MAX as sender failed the 8 Gbit/s floor twice, down to {f('net_10gbe.headline.worst_from_n5_gbit_s', 'gbps', 'Gbit/s')}.</li>
<li><b>Write-cache-off control (STO-04).</b> The 2026-11-28 sync-write figures stay <span class="ns">unverified</span> (cache was on). A 2026-12-01 control with the drive write cache off is sealed and faster in every layout: stripe {claim('hdd_wcache_off[layout_full=hdd-stripe-wcache-off]', SYNC, 'iops', 'iops', 'IOPS')}, RAIDZ1 {claim('hdd_wcache_off[layout_full=hdd-raidz1-wcache-off]', SYNC, 'iops', 'iops', 'IOPS')}, RAIDZ2 {claim('hdd_wcache_off[layout_full=hdd-raidz2-wcache-off]', SYNC, 'iops', 'iops', 'IOPS')}. The “HDD sync writes beat NVMe” observation is not explained by the write cache being on.</li>
<li><b>Tuned dataset and a real file.</b> On production-candidate settings (recordsize=1M, lz4, primarycache=all) HDD RAIDZ1 sequentially read {claim('hdd_tuned[layout_full=hdd-raidz1-tuned]', SEQR1, 'bw_gbps', 'gbps', 'GB/s')} and RAIDZ2 {claim('hdd_tuned[layout_full=hdd-raidz2-tuned]', SEQR1, 'bw_gbps', 'gbps', 'GB/s')}. A 91.6 GB file, sha256-verified with the ARC emptied, wrote at {f('hdd_realfile[layout_full=hdd-raidz1-realfile].write_gbps', 'gbps', 'GB/s')} / {f('hdd_realfile[layout_full=hdd-raidz2-realfile].write_gbps', 'gbps', 'GB/s')} and read at {f('hdd_realfile[layout_full=hdd-raidz1-realfile].read_gbps', 'gbps', 'GB/s')} / {f('hdd_realfile[layout_full=hdd-raidz2-realfile].read_gbps', 'gbps', 'GB/s')} (RAIDZ1 / RAIDZ2). That copy has no Protocol B rails.</li>
<li><b>RAIDZ2 over RAIDZ1 on the hard drives</b> is a judgement, not a measurement: HDD RAIDZ1 reads one stream faster ({claim(z1h, SEQR1, 'bw_gbps', 'gbps', 'GB/s')}) and holds more, but resilver time on 28 TB drives has only been measured at partial fill ({f('hdd_extra.resilver.minutes', 'plain', 'minutes')} for {f('hdd_extra.allocated_tb', 'plain', 'TB')}), so the second parity drive stays.</li>
<li><b>Operations at partial fill (RAIDZ1, 2026-12-03).</b> With {f('hdd_extra.allocated_tb', 'plain', 'TB')} allocated, a scrub took {f('hdd_extra.scrub.minutes', 'plain', 'minutes')} and a resilver {f('hdd_extra.resilver.minutes', 'plain', 'minutes')}. With one drive offline, one sequential reader kept {f('hdd_extra.degraded.seq_j1_pct', 'pct', '%')} of healthy throughput. All five drives read {f('hdd_extra.all_five_read_gbps', 'gbps', 'GB/s')} at once.</li>
<li><b>Real files over 10GbE.</b> From the hard-drive pool, NFS read {f('hdd_extra.nfs.read_gbps', 'gbps', 'GB/s')} and wrote {f('hdd_extra.nfs.write_gbps', 'gbps', 'GB/s')}. To the NVMe pool, NFS wrote {f('net_files.transfers.[id=NET-08&role=n5-receives].gbytes_per_s', 'gbps', 'GB/s')} and read {f('net_files.transfers.[id=NET-08&role=n5-sends].gbytes_per_s', 'gbps', 'GB/s')}.</li>
</ul>
<div class="callout caveat"><b class="t">Limits</b>Hard-drive scrub and resilver were timed at partial fill; full-pool times, and both pools loaded at once, were not measured. Every network figure uses one 10G link; SMB was not tested. The 2026-11-28 STO-04 figures remain unverified (write cache on); use the 2026-12-01 cache-off control when citing sync writes.</div>
</section>
{END}"""



NAS_START, NAS_END = "<!-- nas-network:start -->", "<!-- nas-network:end -->"


def nas_paragraph():
    z2h = HM["raidz2"]
    return (
        f"{NAS_START}<p><b>As a NAS.</b> One 10GbE link has a "
        f"{f('hdd_tier.ten_gbe_line_rate_gbps', 'gbps', 'GB/s')} line rate, and measured iperf3 goodput reached "
        f"{f('net_10gbe.headline.best_toward_n5_gbps', 'gbps', 'GB/s')} toward the N5 MAX. In the post-cache write state, RAIDZ1 sequential write "
        f"({claim(RZ1C, SEQW, 'bw_gbps', 'gbps', 'GB/s')} cold, stage 1) is <i>below</i> that goodput, so sustained "
        f"large ingest can still be drive-bound on this NM790 population. The hard-drive RAIDZ pools read a single "
        f"stream below the measured link ({claim(z2h, SEQR1, 'bw_gbps', 'gbps', 'GB/s')} on RAIDZ2, section 10). "
        f"The N5 MAX as sender failed the 8 Gbit/s floor twice, down to "
        f"{f('net_10gbe.headline.worst_from_n5_gbit_s', 'gbps', 'Gbit/s')}. A single large file copied to the NVMe pool over NFS at "
        f"{f('net_files.transfers.[id=NET-08&role=n5-receives].gbytes_per_s', 'gbps', 'GB/s')} (section 10). SMB was not tested.</p>{NAS_END}"
    )


BAR_START, BAR_END = "<!-- site-bar:start -->", "<!-- site-bar:end -->"
BRAND_START, BRAND_END = "<!-- brand:start -->", "<!-- brand:end -->"
FOOT_START, FOOT_END = "<!-- foot:start -->", "<!-- foot:end -->"
LOGO = os.path.join(D.ROOT, "media", "brand", "reckless-systems-logo-white.svg")
TITLE = "Comprehensive N5 MAX Benchmark"


def logo_uri():
    import base64
    return "data:image/svg+xml;base64," + base64.b64encode(open(LOGO, "rb").read()).decode()


def site_bar():
    a = "color:var(--report-ink);text-decoration:none"
    return (f'{BAR_START}<div style="background:var(--bg-elevated);border-bottom:1px solid var(--grid);padding:10px 28px;font:14px Ubuntu,sans-serif;'
            f'display:flex;gap:18px;flex-wrap:wrap;position:sticky;top:0;z-index:5" class="site-bar">'
            f'<a href="../" style="color:var(--link);text-decoration:none">← {TITLE}: results page</a>'
            f'<a href="N5-MAX-final-report.pdf" style="{a}">Download PDF</a><a href="../#limits" style="{a}">Limits</a></div>{BAR_END}')


def brand_line():
    return (f'{BRAND_START}<div style="display:flex;align-items:center;gap:12px;margin-bottom:10px">'
            f'<img src="{logo_uri()}" alt="Reckless Systems" width="44" height="44">'
            f'<span style="font-family:Orbitron,Ubuntu,sans-serif;font-weight:700;letter-spacing:0.04em;color:var(--report-ink)">'
            f'{TITLE}</span></div>{BRAND_END}')


def footer():
    e, pg = DATA["meta"]["experiments"], DATA["page"]
    last = DATA["vulkan_retest"]["inference_retake"]["date"]
    return (f'{FOOT_START}<footer>Generated {esc(pg["generated_utc"])} at Bitcoin block {f("page.block_height", "id")}. '
            f'Experiments run {esc(e["first"])} to {esc(last)}. Drive labels SN1–SN5 only.'
            f'<br>© 2026 Reckless Systems</footer>{FOOT_END}')


def swap(page, start, end, block, legacy):
    """replace a marked block; on first run, replace the legacy pattern instead"""
    if start in page:
        return re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: block, page, count=1, flags=re.S)
    if re.search(legacy, page, flags=re.S) is None:
        raise SystemExit(f"report/index.html: {legacy!r} not found")
    return re.sub(legacy, lambda _: block, page, count=1, flags=re.S)


def render(page):
    # Migrate the print sheet and inline SVG wells to the report's shared tokens.
    page = page.replace("background:#1c1c1c", "background:var(--bg)")
    page = page.replace('fill="#212121"', 'fill="var(--bg-elevated)"')
    page = swap(page, BAR_START, BAR_END, site_bar(), r'<div style="[^"]*" class="site-bar">.*?</div>')
    page = swap(page, BRAND_START, BRAND_END, brand_line(), r'(?<=<header class="hero">\n)(?=<div class="kicker">)')
    page = swap(page, FOOT_START, FOOT_END, footer(), r'<footer>.*?</footer>')
    page = page.replace(TOC_ANCHOR, TOC_LINK + TOC_ANCHOR, 1) if TOC_LINK not in page else page
    # Keep the older TOC label from colliding if it is still in the file.
    page = page.replace('<a href="#hdd">11 · SATA hard-drive tier (2026-11-28)</a>', TOC_LINK)
    block = section()
    if START in page:
        page = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: block, page, count=1, flags=re.S)
    else:
        anchor = '<section id="appendix">'
        if page.count(anchor) != 1:
            raise SystemExit("report/index.html: appendix anchor not found exactly once")
        page = page.replace(anchor, block + "  " + anchor, 1)
    nas = nas_paragraph()
    if NAS_START in page:
        page = re.sub(re.escape(NAS_START) + r".*?" + re.escape(NAS_END), lambda _: nas, page, count=1, flags=re.S)
    else:
        # first edition of this hook: wrap/replace the frozen 2026-10-08 NAS paragraph
        pat = r"<p><b>As a NAS.</b>.*?</p>"
        if re.search(pat, page, flags=re.S) is None:
            raise SystemExit("report/index.html: As a NAS paragraph not found")
        page = re.sub(pat, nas, page, count=1, flags=re.S)
    return page


def main():
    cur = open(REPORT, encoding="utf-8").read()
    new = render(cur)
    if "--check" in sys.argv:
        if new != cur:
            print("report/index.html addendum is stale: run python3 scripts/site/report_hdd.py", file=sys.stderr)
            return 1
        print("report addendum matches data/sealed-metrics.json")
        return 0
    open(REPORT, "w", encoding="utf-8").write(new)
    print(f"wrote section 10 into {REPORT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
