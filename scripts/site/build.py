#!/usr/bin/env python3
"""Build index.html for the N5 MAX results site from the benchmark data files.

Every measured number on the page is a lookup (``m`` / ``st`` / ``dv``) into the benchmark data and is
emitted as <span class="m" data-src=...> so tests can re-resolve it. Charts and the layout explorer are fed
from the same lookups (embedded JSON); the browser never computes or accepts a value of its own.

Usage: python3 scripts/site/build.py [--check]
  --check  rebuild in memory and fail if the generated HTML differs (CI / tests).
"""
import html
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import data as D  # noqa: E402

OUT = os.path.join(D.ROOT, "index.html")
REPORT = os.path.join(D.ROOT, "report", "index.html")
DATA = D.load()


class BuildError(Exception):
    pass


def esc(s):
    return html.escape(str(s), quote=True)


# ---------------------------------------------------------------- lookups -> spans
def m(path, kind, unit=""):
    v = D.resolve(DATA, path)
    txt = D.fmt_number(v, kind)
    u = f"&nbsp;{unit}" if unit else ""
    return f'<span class="m" data-src="{esc(path)}" data-kind="{kind}" title="{esc(path)}">{txt}</span>{u}'


def flags_of(test_path):
    t = D.resolve(DATA, test_path)
    return t


def st(test_path, field, kind, unit="", claim=True):
    """A storage test value with its seal flags. claim=True refuses non-publishable values."""
    t = flags_of(test_path)
    if claim and not t.get("publishable", False):
        raise BuildError(f"{test_path}.{field} is not publishable and cannot back a claim")
    if t.get("provisional"):
        return '<span title="repeat runs disagreed, so no figure is published">—</span>'
    out = m(f"{test_path}.{field}", kind, unit)
    if t.get("unverified"):
        out += f' <span class="tag ns" title="{esc(t["unverified"])}">unverified</span>'
    elif t.get("steady") is False:
        out += ' <span class="tag ns" title="rails.steadiness.steady == false">non-steady</span>'
    return out


def dv(name, paths, unit=""):
    v, kind = D.derive(DATA, name, paths)
    txt = D.fmt_number(v, kind)
    u = f"&nbsp;{unit}" if unit else ""
    return f'<span class="m" data-derive="{name}" data-src="{esc("|".join(paths))}" data-kind="{kind}" title="{esc(name + ": " + " | ".join(paths))}">{txt}</span>{u}'


# ---------------------------------------------------------------- path helpers
def ZC(lf):
    return f"zfs_stage12_cold[layout_full={lf}]"


def ZM(lf):
    return f"zfs_stage12_metadata[layout_full={lf}]"


def FC(lf):
    return f"fs_controls_cold[layout_full={lf}]"


def FW(lf):
    return f"fs_controls_warm[layout_full={lf}]"


def HC(layout):
    return f"hdd_cold[layout_full=hdd-{layout}-none]"


def HM(layout):
    return f"hdd_metadata[layout_full=hdd-{layout}-metadata]"


def T(base, test):
    return f"{base}.tests.{test}"


def AI(model, backend, pool):
    return f"ai_final[model={model}&backend={backend}&pool^={pool}].metrics"


def DG(layout):
    return f"degraded_stage7[layout={layout}]"


SEQR, SEQW = "STO-01_seq_read_1M_j4", "STO-01_seq_write_1M_j4"
R4R, R4W, R16W = "STO-02_rand_read_4k_j4", "STO-02_rand_write_4k_j4", "STO-02_rand_write_16k_j4"
MIX, SYNC = "STO-03_mixed_70r30w_16k_j4", "STO-04_sync_write_16k_j4"

RZ1, RZ2, R10 = ZC("stage1-raidz1-full"), ZC("stage2-raidz2-full"), ZC("stage1-raid10-full")
R10S = ZC("stage2-raid10+spare-full")
BR5, BR6, BR10 = FC("stage5-btrfs-raid5-full"), FC("stage5-btrfs-raid6-full"), FC("stage5-btrfs-raid10-full")
MD5, MD6, MD10 = FC("stage5-mdadm-ext4-raid5-full"), FC("stage5-mdadm-ext4-raid6-full"), FC("stage5-mdadm-ext4-raid10-full")
X1, X4 = ZC("stage1-single-x1-full"), ZC("stage2-single-x4-full")
SEQR1 = "STO-01_seq_read_1M_j1"
# NVMe vs HDD: like-for-like 5-wide cells, primarycache=metadata (the cells the lab HDD-vs-NVMe comparison uses)
TIER_PAIRS = [("stripe", ZM("stage2-raid0-full"), HM("stripe")), ("raidz1", ZM("stage2-raidz1-full"), HM("raidz1")),
              ("raidz2", ZM("stage2-raidz2-full"), HM("raidz2"))]
HZ1, HZ2, HST = HM("raidz1"), HM("raidz2"), HM("stripe")
TIER = "hdd_tier"
NET = "net_10gbe"

LAYOUT_NAMES = {
    "single-x1": "Single drive · Gen4 ×1",
    "single-x4": "Single drive · Gen4 ×4",
    "mirror2": "ZFS mirror · 2 drives",
    "raid0": "ZFS stripe (RAID0) · control",
    "raid10": "ZFS RAID10 · 4× ×1",
    "raid10+spare": "ZFS RAID10 + hot spare",
    "raidz1": "ZFS RAIDZ1 · 5-wide",
    "raidz2": "ZFS RAIDZ2 · 5-wide",
    "btrfs-raid10": "btrfs raid10 · 4× ×1",
    "btrfs-raid5": "btrfs raid5 · 5-wide",
    "btrfs-raid6": "btrfs raid6 · 5-wide",
    "mdadm-ext4-raid10": "mdadm raid10 + ext4 · 4× ×1",
    "mdadm-ext4-raid5": "mdadm raid5 + ext4 · 5-wide",
    "mdadm-ext4-raid6": "mdadm raid6 + ext4 · 5-wide",
    "hdd-stripe": "HDD stripe · 5× 28 TB · control",
    "hdd-raidz1": "HDD RAIDZ1 · 5× 28 TB",
    "hdd-raidz2": "HDD RAIDZ2 · 5× 28 TB",
}
MODEL_NAMES = {
    "smoke-qwen3-0.6b-q8": "Qwen3 0.6B Q8 (smoke test)",
    "llama2-7b-q4-0": "Llama-2 7B Q4_0",
    "gpt-oss-20b-mxfp4": "gpt-oss-20b MXFP4",
    "gemma-4-26b-a4b-q4km": "Gemma 4 26B-A4B Q4_K_M",
    "qwen3.8-27b-ud-q4kxl": "Qwen3.8-27B dense Q4_K_XL",
    "qwen3.8-27b-ud-q8kxl": "Qwen3.8-27B dense Q8_K_XL",
    "gpt-oss-120b-mxfp4": "gpt-oss-120b MXFP4",
    "qwen3.5-122b-a10b-q4km": "Qwen3.5-122B-A10B Q4_K_M",
    "deepseek-v4-flash-0731-iq2xxs-antirez": "DeepSeek V4 Flash IQ2_XXS",
    "deepseek-v31-ud-q2kxl": "DeepSeek V3.1 Q2_K_XL",
    "kimi-k2-thinking-smol-iq1kt": "Kimi K2 Thinking IQ1",
}

CHARTS = []  # embedded chart specs: every value carries its src path


def series(label, paths, color):
    vals = []
    for p in paths:
        if p is None:
            vals.append(None)
            continue
        vals.append(D.resolve(DATA, p))
    return {"label": label, "values": vals, "src": paths, "color": color}


def chart(cid, ctype, title, labels, sers, unit, caption, **opts):
    CHARTS.append({"id": cid, "type": ctype, "title": title, "labels": labels, "series": sers, "unit": unit, **opts})
    return (f'<figure class="chart"><figcaption>{esc(title)}</figcaption>'
            f'<div class="chart-box{" tall" if opts.get("tall") else ""}"><canvas id="{cid}" role="img" aria-label="{esc(title)}"></canvas></div>'
            f'<p class="cap">{caption}</p></figure>')


def table(head, rows, cls="data"):
    h = "".join(f"<th>{c}</th>" for c in head)
    def cell(i, value):
        label = f' data-label="{esc(head[i])}"' if cls == "data comparison" and i in (2, 3) else ""
        return f"<td{label}>{value}</td>"

    b = "".join("<tr>" + "".join(cell(i, c) for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f'<div class="tbl"><table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


# Chart series name theme.css tokens (resolved per light/dark theme in js/results-charts.js), never hex.
# Layout colours (--raid10, --raidz1, ...) are reserved for layouts; metrics, backends and models use these.
C1, C2, C3 = "--chart-1", "--chart-2", "--chart-3"  # copper = the emphasised series, then neutrals
VK_C = "--ai-vulkan"
NV, NV_S, HD, HD_S = "--tier-nvme", "--tier-nvme-soft", "--tier-hdd", "--tier-hdd-soft"  # NVMe vs hard-drive tiers
MODEL_C = {"gpt-oss-20b-mxfp4": "--model-1", "gpt-oss-120b-mxfp4": "--model-2",
           "muse-glimmer-1.5-30b": "--model-3", "qwen3.5-122b-a10b-q4km": "--model-4"}  # same as the report


# ---------------------------------------------------------------- sections
TITLE = "Comprehensive N5 MAX Benchmark"
EXT = "external"


def spec(sid, kind, unit=""):
    """a rated (manufacturer or standard) figure from data/external.json, linked to its source"""
    path = f"{EXT}.specs.[id={sid}]"
    rec = D.resolve(DATA, path)
    return f'{m(path + ".value", kind, unit)}<a class="src" href="{esc(rec["url"])}" title="{esc(rec["source"])}">↗</a>'


def inference_path(model, metric, depth=0):
    if model in ("mg15", "q27"):
        return f"vulkan_retest.inference_retake.matched_models.results.[model={model}&depth={depth}&metric={metric}].tps"
    return f"vulkan_retest.inference_retake.results.[model={model}&medium=NVMe&load=none&depth={depth}&metric={metric}].tps"


def hero():
    meta = DATA["meta"]
    reads = "".join(
        f'<div><dt>{label}</dt><dd>{st(T(pool, test), "bw_gbps", "gbps", "GB/s")}</dd></div>'
        for label, pool, test in [("NVMe RAIDZ1, the default", RZ1, SEQR), ("NVMe RAID10, for VMs", R10, SEQR),
                                  ("Hard-drive RAIDZ2, one stream", HZ2, SEQR1)]
    )
    return f"""
<header class="hero" id="top">
  <div class="wrap">
    <p class="eyebrow">Minisforum N5 MAX · Ryzen AI Max+ 395 · 128&nbsp;GB unified memory · 5× 4&nbsp;TB NVMe · 5× 28&nbsp;TB SATA HDD</p>
    <div class="intro">
    <h1>{TITLE.replace("N5 MAX", "<span>N5 MAX</span>")}</h1>
    <p class="sub">A small box with a 16-core Ryzen AI Max+, 128&nbsp;GB of unified memory, five NVMe slots, five 3.5″ bays and two 10GbE ports.
      We ran it for three months: every pool layout on the NVMe and the hard drives, hour-long soaks, drive failures and rebuilds,
      local LLMs from 0.6B to a trillion parameters, and 10GbE file transfers. This page says what it is good for and how to set it up.</p>
    <p class="status"><span class="tag">Experiments run {esc(meta["experiments"]["first"])} to {esc(DATA["vulkan_retest"]["inference_retake"]["date"])}</span></p>
    </div>
    <div class="readout">
      <p>gpt-oss-20b · Vulkan decode</p>
      <strong>{m(inference_path('20b', 'tg128'), 'toks', 'tok/s')}</strong>
      <p class="also">gpt-oss-120b: {m(inference_path('120b', 'tg128'), 'toks', 'tok/s')}</p>
      <p>Recommended pools · cold reads</p>
      <dl>{reads}</dl>
    </div>
  </div>
</header>"""


def tldr():
    rows = [
        ["<a href='#ai-box'>Local AI and RAG box</a>",
         "<b>ZFS RAIDZ1</b> across all five NVMe; keep models resident in memory",
         f"{m(RZ1 + '.usable_tib', 'tib', 'TiB')} usable · {st(T(RZ1, SEQR), 'bw_gbps', 'gbps', 'GB/s')} cold reads · "
         f"{m(DG('zfs-raidz1') + '.ratios.' + SEQR + '.degraded_pct_of_healthy', 'pct', '%')} of reads kept with a drive out"],
        ["<a href='#vm-server'>AI + VM server (Proxmox)</a>",
         "<b>ZFS RAID10</b> on the four ×1 drives for VM disks",
         f"sync 16K {st(T(R10, SYNC), 'iops', 'iops', 'IOPS')} vs {st(T(RZ1, SYNC), 'iops', 'iops', 'IOPS')} on RAIDZ1 · "
         f"mixed {st(T(R10, MIX), 'iops', 'iops', 'IOPS')}"],
        ["<a href='#archive'>Media and file archive</a>",
         "<b>ZFS RAIDZ2</b> 5-wide; RAIDZ1 if capacity matters more",
         f"{m(RZ2 + '.usable_tib', 'tib', 'TiB')} · {st(T(RZ2, SEQR), 'bw_gbps', 'gbps', 'GB/s')} cold reads · survives two failures · "
         f"rebuild {dv('minutes', [DG('zfs-raidz2') + '.rebuild_wall_s'], 'min')}"],
        ["<a href='#tiers'>Bulk storage and backups</a>",
         "<b>ZFS RAIDZ2</b> on the five SATA hard drives, as a second pool beside the NVMe",
         f"{m(HZ2 + '.usable_tib', 'tib', 'TiB')} usable · {st(T(HZ2, SEQR1), 'bw_gbps', 'gbps', 'GB/s')} single-stream reads · "
         f"{st(T(HZ2, SEQW), 'bw_gbps', 'gbps', 'GB/s')} sustained writes"],
        ["<a href='#big-models'>Models larger than memory</a>",
         "<b>No recommendation</b>",
         f"decode {m(AI('kimi-k2-thinking-smol-iq1kt', 'HIP', 'btrfs') + '.tg128_card', 'toks', 'tok/s')} to "
         f"{m(AI('deepseek-v31-ud-q2kxl', 'HIP', 'btrfs') + '.tg128_card', 'toks', 'tok/s')} on every pool tested · not usable interactively"],
    ]
    return f"""
<section id="verdict" class="band">
  <div class="wrap">
    <h2>The short version</h2>
    <ul class="take tldr">
      <li><b>It is a local-AI box first.</b> Mixture-of-experts models that fit in memory run at interactive speed: gpt-oss-120b decodes at {m(inference_path('120b', 'tg128'), 'toks', 'tok/s')} on Vulkan, and once a model is loaded the storage pool makes no difference.</li>
      <li><b>The NVMe slots are not equal.</b> Four run at PCIe Gen4&nbsp;×1 (one drive reads about {st(T(X1, SEQR), 'bw_gbps', 'gbps', 'GB/s')}) and one at ×4 ({st(T(X4, SEQR), 'bw_gbps', 'gbps', 'GB/s')}). Striping all five reaches {st(T(BR5, SEQR), 'bw_gbps', 'gbps', 'GB/s')}, so the layout matters more than the SSD.</li>
      <li><b>ZFS RAIDZ1 across the five NVMe is the default.</b> {m(RZ1 + '.usable_tib', 'tib', 'TiB')} usable, and it kept {m(DG('zfs-raidz1') + '.ratios.' + SEQR + '.degraded_pct_of_healthy', 'pct', '%')} of its read speed with a drive pulled. btrfs raid5 reads a little faster when healthy and collapses to {m(DG('btrfs-raid5') + '.ratios.' + SEQR + '.degraded_pct_of_healthy', 'pct', '%')} when a drive fails.</li>
      <li><b>The five hard drives are the capacity tier.</b> RAIDZ2 on them holds {m(HZ2 + '.usable_tib', 'tib', 'TiB')}. Their controller's Gen3&nbsp;×2 uplink ({m(TIER + '.uplink_spec_gbps', 'gbps', 'GB/s')}) is not the limit: the drives are, at {st(T(HST, SEQR1), 'bw_gbps', 'gbps', 'GB/s')} at best.</li>
      <li><b>10GbE works, best as a receiver.</b> iperf3 reached {m(NET + '.headline.best_toward_n5_gbit_s', 'gbps', 'Gbit/s')} toward the N5 MAX; sending, it fell as low as {m(NET + '.headline.worst_from_n5_gbit_s', 'gbps', 'Gbit/s')}.</li>
      <li><b>Warm reads measure memory, not disks.</b> Cached reads hit about {st(T(FW('stage5-btrfs-raid5-full'), SEQR), 'bw_gbps', 'gbps', 'GB/s')} on every layout.</li>
    </ul>
    <h3>Recommendations at a glance</h3>
    {table(["Use case", "Recommended configuration", "Measurements"], rows, "data glance")}
    <p class="note">All of these fit in one box: see <a href="#optimal">the recommended build</a> for how the NVMe and hard-drive pools divide the work.
      Avoid for primary data: <a href="#avoid">btrfs raid5/6, mdadm parity for VMs, btrfs raid10 for single-stream reads</a>.</p>
  </div>
</section>"""


def hardware():
    x = "hdd_extra."
    slots = [
        ["SSD A (front, heatsinked)", "Lexar NM790 4&nbsp;TB · SN5", "PCIe Gen4 ×4 lanes", spec("pcie4-x4", "gbps", "GB/s"),
         f"{spec('nm790-read', 'mbps', 'MB/s')} read · {spec('nm790-write', 'mbps', 'MB/s')} write",
         st(T(X4, SEQR), "bw_gbps", "gbps", "GB/s")],
        ["SSD B, SSD C (front, heatsinked)", "Lexar NM790 4&nbsp;TB · SN2, SN1", "PCIe Gen4 ×1 lane each", spec("pcie4-x1", "gbps", "GB/s"),
         "as above", st(T(X1, SEQR), "bw_gbps", "gbps", "GB/s")],
        ["SSD D, SSD E (back of the board, no heatsink)", "Lexar NM790 4&nbsp;TB · SN3, SN4", "PCIe Gen4 ×1 lane each", spec("pcie4-x1", "gbps", "GB/s"),
         "as above", "same drive and link as SN1"],
        ["3.5″ bays 1–5", "Seagate Exos ST28000NM000C 28&nbsp;TB, 7200&nbsp;rpm", "SATA 6&nbsp;Gb/s via a JMB58x on PCIe Gen3 ×2 lanes",
         m(TIER + ".uplink_spec_gbps", "gbps", "GB/s") + " shared",
         f"{spec('st28000nm000c-sustained', 'mbps', 'MB/s')} sustained",
         f"{m(x + 'per_drive.seq_outer_max_mbps', 'mbps', 'MB/s')} outer zone, one drive"],
        ["Data network", "2× 10GbE, Realtek RTL8127 (one port used per test)", "10GbE to a 10GbE switch, MTU 1500 (jumbo frames in the tuning pass)", m(NET + ".line_rate_gbps", "gbps", "GB/s"),
         "—", f"{m(NET + '.headline.best_toward_n5_gbit_s', 'gbps', 'Gbit/s')} iperf3 toward the N5 MAX"],
    ]
    rows = [
        ["CPU and graphics", "AMD Ryzen AI Max+ 395 (16 cores), Radeon 8060S integrated graphics"],
        ["Memory", f"128&nbsp;GB LPDDR5X unified memory, shared by the CPU and GPU · rated {spec('lpddr5x-bandwidth', 'gbps', 'GB/s')}"],
        ["Management network", "A separate 1GbE link"],
        ["Clients", "10GbE machines on the access LAN and on a storage VLAN"],
        ["Software", "NVMe storage and AI tests ran on a dedicated Fedora test image booted from USB; the hard-drive layout suite ran in a disposable test guest; "
                     "hard-drive operations and network tests ran on a Proxmox VE host"],
    ]
    return f"""
<section id="hardware" class="band alt">
  <div class="wrap">
    <h2>Hardware configuration</h2>
    <p class="lede">What was in each slot, what it is rated for, and the best single-device figure we measured on it. Rated figures are the manufacturer's or the interface standard's (follow ↗ for the source); measured figures are ours.</p>
    {table(["Slot", "Device", "Interface", "Rated link", "Rated device", "Measured"], slots, "data")}
    {table(["Part", "Configuration under test"], rows, "data glance")}
    <p class="note">Drive labels SN1–SN5 are ours; serial numbers are not published. Network: this unit reported a Realtek RTL8127 10GbE controller on both ports; the vendor's spec table, as archived 2026-09-11, lists one 10GbE and one 5GbE port. Each pool layout (stripe, RAID10, mirror, RAIDZ and the btrfs and mdadm equivalents) was built on these drives, measured, and torn down.</p>
  </div>
</section>"""


def env(key):
    return esc(DATA["environment"][key])


def ai_software(data_dir, table_class):
    rows = []
    for entry in DATA["environment"]["ai_software"]:
        date = "Date unavailable"
        if entry["date"]:
            value = esc(entry["date"])
            date = f'<time datetime="{value}">{value}</time> ({esc(entry["event"])})'
            if entry.get("source"):
                date = f'<a href="{esc(entry["source"])}">{date}</a>'
        version = esc(entry["version"])
        if len(version) > 36:
            version = f'<span style="overflow-wrap:anywhere">{version}</span>'
        rows.append([esc(entry["tool"]), version, date, esc(entry["tests"])])
    return (
        '<h3 id="ai-software">AI software releases by test</h3>\n'
        '<p>Dates use UTC. Source snapshots and Fedora package builds are identified separately from upstream releases. '
        'The date of the test is separate from the date of its software.</p>\n'
        '<p>The September AI campaign used the Fedora 43 live image and Linux 7.2.4-100.fc43. Its image lists '
        'linux-firmware and amd-gpu-firmware 20260910-1.fc43. The December inference and DFlash tests used Fedora 44 '
        'with Proxmox host kernel 7.3.8-1-pve.</p>\n'
        + table(["Tool", "Version used", "Release or source date", "Tests"], rows, table_class)
        + f'\n<p><a href="{data_dir}/environment.json">Machine-readable software record</a></p>'
    )


def methodology():
    soak = "soak[layout=raidz1&test_id=SOAK-02_mixed_70r30w_16k_j4]"
    return f"""
<section id="method" class="band">
  <div class="wrap">
    <h2>Testing methodology</h2>
    <p class="lede">We set out to saturate the box, not to catch it at its best for a few seconds. Write tests run until the drives' cache is spent, long runs check that rates and temperatures hold, and every published storage figure carries proof that it had settled.</p>
    <ul class="method">
      <li><b>Storage suite.</b> The same fio suite runs on every pool: sequential 1M reads and writes, 4K and 16K random IO, a 70/30 mixed load, 16K sync writes and a small-file copy. ZFS random, mixed and sync tests run on zvols; btrfs and mdadm run on files.</li>
      <li><b>Durations come from the data.</b> Each write test's warm-up is derived from how long that IO class took to converge on this hardware, and each published case carries a steadiness check: the rate must have plateaued in the measured window. Figures that failed it are labelled <b>non-steady</b> and never back a recommendation.</li>
      <li><b>Sustained, not burst.</b> ZFS pools were fully written before measuring, so write figures are post-cache rates. Caches are excluded per test: direct IO, and <span class="mono">primarycache=none</span> on ZFS or dropped page caches on btrfs and mdadm for the <i>cold</i> figures.</li>
      <li><b>Hour-long soaks.</b> One-hour mixed and sequential-write soaks on RAIDZ1 and on a stripe, sized to exhaust the drives' cache, with drive and SoC temperatures logged every second (RAIDZ1 mixed held {m(soak + '.bw_gbps', 'gbps', 'GB/s')} with drives peaking at {m(soak + '.drive_temp_max_c', 'c', '°C')}).</li>
      <li><b>Drive failure and rebuild.</b> ZFS RAIDZ1 and RAIDZ2 and btrfs raid10, raid5 and raid6 were each filled to 50&nbsp;% with incompressible data, a member was failed, reads were measured degraded, the pool was rebuilt onto a replacement, and writes were measured again. No-failure controls ran the same sequence without the failure.</li>
      <li><b>Hard drives.</b> The same suite on the five SATA drives in stripe, RAIDZ1 and RAIDZ2, plus per-drive zone reads, all five drives at once, a scrub, a resilver and degraded reads on a pool holding {m('hdd_extra.allocated_tb', 'plain', 'TB')}, and a sync-write control with the drive write cache off.</li>
      <li><b>Network.</b> iperf3 in each direction with one and four streams, bidirectional and longer runs, against a LAN client and a storage-VLAN client; then real large-file copies over NFS, rsync and scp with sha256 checked at the receiver; then a tuning pass on the clients and switch.</li>
      <li><b>Local AI.</b> The December results use llama.cpp with Vulkan for pp512 and tg128 at cached depths through 32k. Glimmer DFlash uses a separate llama-server test. The September HIP campaign supplies the storage-loading and oversized-model results.</li>
      <li><b>Test environment, NVMe pools and local AI.</b> {env("image")}.</li>
      <li><b>Test environment, hard drives and network.</b> {env("host")}. Network link partners: {env("clients")}.</li>
      <li><b>What we exclude.</b> Runs with a drive whose PCIe link trained below Gen4 are excluded. A dash means repeat runs disagreed, so no figure is published. Hard-drive sync writes taken with the write cache on carry an <b>unverified</b> tag.</li>
      <li><b>Every number on this page is a lookup</b> into <a href="data/sealed-metrics.json">sealed-metrics.json</a> (campaign measurements), the <a href="data/vulkan-retest.json">AI retest data</a>, or <a href="data/external.json">external.json</a> (rated specs and other publications' figures, each with its source). Hover a figure to see its key.</li>
    </ul>
    {ai_software("data", "data")}
  </div>
</section>"""


def optimal():
    nz1 = ZM("stage2-raidz1-full")
    rows = [
        ["Hot tier", "5× 4&nbsp;TB NVMe", "<b>ZFS RAIDZ1</b> 5-wide",
         "Models, RAG index, documents, active projects",
         f"{m(RZ1 + '.usable_tib', 'tib', 'TiB')} · {st(T(RZ1, SEQR), 'bw_gbps', 'gbps', 'GB/s')} cold reads · "
         f"{m(DG('zfs-raidz1') + '.ratios.' + SEQR + '.degraded_pct_of_healthy', 'pct', '%')} of reads kept with a drive out"],
        ["Hot tier, VM-heavy alternative", "The four Gen4 ×1 NVMe drives", "<b>ZFS RAID10</b>",
         "VM and database zvols, <span class='mono'>sync</span> left on",
         f"{m(R10 + '.usable_tib', 'tib', 'TiB')} · sync 16K {st(T(R10, SYNC), 'iops', 'iops', 'IOPS')} vs {st(T(RZ1, SYNC), 'iops', 'iops', 'IOPS')} on RAIDZ1"],
        ["Capacity tier", "5× 28&nbsp;TB SATA HDD", "<b>ZFS RAIDZ2</b> 5-wide",
         "Media, backups, archives, snapshots replicated from the hot tier",
         f"{m(HZ2 + '.usable_tib', 'tib', 'TiB')} · {st(T(HZ2, SEQR1), 'bw_gbps', 'gbps', 'GB/s')} single-stream reads · "
         f"{st(T(HZ2, SEQW), 'bw_gbps', 'gbps', 'GB/s')} sustained writes"],
        ["Network", "2×10GbE ports; one link per test", "iperf3 TCP, MTU 1500", "Clients",
         f"Up to {m(NET + '.headline.best_toward_n5_gbit_s', 'gbps', 'Gbit/s')} toward the N5 MAX (PASS). "
         f"As sender, the N5 MAX had a {m(NET + '.headline.worst_from_n5_gbit_s', 'gbps', 'Gbit/s')} FAIL on one bidirectional leg."],
    ]
    return f"""
<section id="optimal" class="band alt">
  <div class="wrap">
    <h2>The recommended build, using everything we tested</h2>
    <p class="lede">Two pools with two jobs. The NVMe drives are the fast tier and the five SATA hard drives are the capacity tier.
      Neither pool can do the other's job well, and the measurements show where the line falls.</p>
    {table(["Tier", "Hardware", "Layout", "Holds", "Backed by (measured)"], rows, "data glance")}
    {net_extra()}
    <h3>Why the work splits this way</h3>
    <ul class="take">
      <li><b>Random IO belongs on NVMe.</b> On the same 5-wide RAIDZ1 layout, NVMe does {dv('ratio', [T(nz1, R4R) + '.iops', T(HZ1, R4R) + '.iops'], '×')} the 4K random reads of the hard drives
        ({st(T(nz1, R4R), 'iops', 'iops', 'IOPS')} against {st(T(HZ1, R4R), 'iops', 'iops', 'IOPS')}). VM disks, databases, the vector index and anything a person waits on go on NVMe.</li>
      <li><b>Sustained sequential writes are close to a tie.</b> Once the NM790's cache is spent, on the same RAIDZ1 layout NVMe wrote {st(T(nz1, SEQW), 'bw_gbps', 'gbps', 'GB/s')} and the hard drives wrote {st(T(HZ1, SEQW), 'bw_gbps', 'gbps', 'GB/s')}.
        Large ingests and backup streams give up little by landing on the hard drives.</li>
      <li><b>The hard drives hold far more.</b> HDD RAIDZ1 holds {m(HZ1 + '.usable_tib', 'tib', 'TiB')}, {dv('ratio', [HZ1 + '.usable_tib', RZ1 + '.usable_tib'], '×')} the NVMe RAIDZ1's {m(RZ1 + '.usable_tib', 'tib', 'TiB')}. RAIDZ2 still holds {m(HZ2 + '.usable_tib', 'tib', 'TiB')}.</li>
      <li><b>Keep ARC metadata caching on for the hard-drive pool.</b> On HDD RAIDZ2, caching metadata lifted 4K random reads from {st(T(HC('raidz2'), R4R), 'iops', 'iops', 'IOPS')} to {st(T(HZ2, R4R), 'iops', 'iops', 'IOPS')}
        and 16K random writes from {st(T(HC('raidz2'), R16W), 'iops', 'iops', 'IOPS')} to {st(T(HZ2, R16W), 'iops', 'iops', 'IOPS')}. Never set <span class="mono">primarycache=none</span> on it.</li>
      <li><b>The SATA controller is not the bottleneck.</b> The fastest hard-drive figure, {st(T(HST, SEQR1), 'bw_gbps', 'gbps', 'GB/s')} (stripe, one stream), is under the Gen3&nbsp;×2 uplink's {m(TIER + '.uplink_spec_gbps', 'gbps', 'GB/s')} line rate. The drives set the speed.</li>
      <li><b>Why RAIDZ2 and not RAIDZ1 on the hard drives.</b> HDD RAIDZ1 reads a single stream faster ({st(T(HZ1, SEQR1), 'bw_gbps', 'gbps', 'GB/s')} against {st(T(HZ2, SEQR1), 'bw_gbps', 'gbps', 'GB/s')}) and holds more. A RAIDZ1 resilver took {m('hdd_extra.resilver.minutes', 'plain', 'minutes')} with only {m('hdd_extra.allocated_tb', 'plain', 'TB')} allocated, and a full pool holds many times that, so we keep the second parity drive.</li>
      <li><b>On the network, the tiers sit on opposite sides of a measured 10GbE link.</b> iperf3 reached {m(NET + '.headline.best_toward_n5_gbit_s', 'gbps', 'Gbit/s')} ({m(NET + '.headline.best_toward_n5_gbps', 'gbps', 'GB/s')}) toward the N5 MAX on one 10G path at MTU 1500, below the {m(TIER + '.ten_gbe_line_rate_gbps', 'gbps', 'GB/s')} line rate. HDD RAIDZ2 reads a single stream at {st(T(HZ2, SEQR1), 'bw_gbps', 'gbps', 'GB/s')}, so a client of the hard-drive pool is array-bound. The N5 MAX as sender failed the 8 Gbit/s floor twice, down to {m(NET + '.headline.worst_from_n5_gbit_s', 'gbps', 'Gbit/s')}.</li>
    </ul>
    <h3>What the data does not support</h3>
    <ul class="gaps">
      <li>Scrub, resilver and degraded reads on the hard drives were timed on RAIDZ1 at partial fill (see <a href="#tiers">both tiers</a>). A full pool takes longer, by how much is not measured.</li>
      <li>Both pools under load at the same time was not tested, so whether the NVMe and SATA paths contend is unknown.</li>
      <li>Hard-drive sync-write figures taken with the drive write cache on are marked <b>unverified</b>. The write-cache-off control is the figure to cite ({st(T('hdd_wcache_off[layout_full=hdd-raidz2-wcache-off]', SYNC), 'iops', 'iops', 'IOPS')} on RAIDZ2). Don't put sync-heavy work on the hard drives anyway: their random IO is the weak point.</li>
      <li>Every network figure uses one 10G link. SMB and both ports at once were not tested.</li>
    </ul>
  </div>
</section>"""


def hdd_ops_rows():
    x = "hdd_extra."
    return [
        ["One drive, outer to inner zone, sequential read", f"{m(x + 'per_drive.seq_outer_max_mbps', 'plain')} to {m(x + 'per_drive.seq_inner_min_mbps', 'plain', 'MB/s')}"],
        ["All five drives read at once, outer zone", m(x + "all_five_read_gbps", "gbps", "GB/s")],
        ["Scrub", f"{m(x + 'scrub.minutes', 'plain', 'minutes')}, {m(x + 'scrub.errors', 'count')} errors"],
        ["Resilver onto one drive (RAIDZ1)", m(x + "resilver.minutes", "plain", "minutes")],
        ["Sequential read with one drive offline, one job", m(x + "degraded.seq_j1_pct", "pct", "% of healthy")],
        ["NFS over 10GbE from the pool, read / write", f"{m(x + 'nfs.read_gbps', 'gbps')} / {m(x + 'nfs.write_gbps', 'gbps', 'GB/s')}"],
    ]


def net_extra():
    rows = []
    for i, t in enumerate(DATA["net_files"]["transfers"]):
        p = f"net_files.transfers.[id={t['id']}&role={t['role']}]"
        rows.append([t["tool"], "N5 MAX sends" if t["role"] == "n5-sends" else "N5 MAX receives",
                     m(p + ".gbytes_per_s", "gbps", "GB/s"), m(p + ".gbit_per_s", "gbps", "Gbit/s")])
    tuned = "".join(
        f"<li>{'Storage-VLAN' if r['peer'] == 'vlan-client' else 'LAN'} client, {esc(r['what'])}: "
        f"{m(f'net_tuning.n5_sends.[peer={r["peer"]}&id={r["id"]}].goodput_gbit_s', 'gbps', 'Gbit/s')} ({esc(r['verdict'])})</li>"
        for r in DATA["net_tuning"]["n5_sends"])
    return f"""<h3>Copying a real file over 10GbE</h3>
    {table(["Tool", "Direction", "GB/s", "Gbit/s"], rows, "data")}
    <p class="note">One file of about 31&nbsp;GB, one 10G link, MTU 1500, sha256 checked at the receiver.</p>
    <h3>After network tuning</h3>
    <p>No tuning setting was kept on the N5 MAX. After the client and switch changes, the N5 MAX sending measured:</p>
    <ul class="take">{tuned}</ul>"""


def tiers():
    labels = ["Stripe (control)", "RAIDZ1", "RAIDZ2"]

    def pub(base, test, field):
        t = D.resolve(DATA, T(base, test))
        return T(base, test) + "." + field if t.get("publishable") else None

    c1 = chart("c-tier-seq", "bar", "Sequential throughput, NVMe vs hard drives (5-wide, GB/s)", labels,
               [series("NVMe read 1M", [pub(n, SEQR, "bw_gbps") for _, n, _ in TIER_PAIRS], NV),
                series("HDD read 1M", [pub(h, SEQR, "bw_gbps") for _, _, h in TIER_PAIRS], HD),
                series("NVMe write 1M", [pub(n, SEQW, "bw_gbps") for _, n, _ in TIER_PAIRS], NV_S),
                series("HDD write 1M", [pub(h, SEQW, "bw_gbps") for _, _, h in TIER_PAIRS], HD_S)],
               "GB/s", "fio 1M, four jobs, primarycache=metadata, drives preconditioned. Reads are where NVMe pulls away; sustained writes are level on RAIDZ1 and far closer than reads on the other layouts.")
    c2 = chart("c-tier-iops", "bar", "Random IO, NVMe vs hard drives (5-wide, IOPS, log scale)", labels,
               [series("NVMe 4K read", [pub(n, R4R, "iops") for _, n, _ in TIER_PAIRS], NV),
                series("HDD 4K read", [pub(h, R4R, "iops") for _, _, h in TIER_PAIRS], HD),
                series("NVMe 4K write", [pub(n, R4W, "iops") for _, n, _ in TIER_PAIRS], NV_S),
                series("HDD 4K write", [pub(h, R4W, "iops") for _, _, h in TIER_PAIRS], HD_S)],
               "IOPS", "fio on zvols, four jobs, primarycache=metadata. Note the log scale: each gridline is ten times the one below.",
               log=True)
    rows = []
    for lay, n, h in TIER_PAIRS:
        for tier, base in (("NVMe", n), ("HDD", h)):
            rows.append([labels[["stripe", "raidz1", "raidz2"].index(lay)] if tier == "NVMe" else "", tier,
                         m(base + ".usable_tib", "tib"),
                         st(T(base, SEQR1), "bw_gbps", "gbps", claim=False), st(T(base, SEQR), "bw_gbps", "gbps", claim=False),
                         st(T(base, SEQW), "bw_gbps", "gbps", claim=False), st(T(base, R4R), "iops", "iops", claim=False),
                         st(T(base, R4W), "iops", "iops", claim=False), st(T(base, MIX), "iops", "iops", claim=False),
                         st(T(base, SYNC), "iops", "iops", claim=False)])
    ratio_rows = []
    for lay, n, h in TIER_PAIRS:
        ratio_rows.append([labels[["stripe", "raidz1", "raidz2"].index(lay)],
                           dv("ratio", [T(n, SEQR) + ".bw_gbps", T(h, SEQR) + ".bw_gbps"], "×"),
                           dv("ratio", [T(n, SEQW) + ".bw_gbps", T(h, SEQW) + ".bw_gbps"], "×"),
                           dv("ratio", [T(n, R4R) + ".iops", T(h, R4R) + ".iops"], "×"),
                           dv("ratio", [T(n, R4W) + ".iops", T(h, R4W) + ".iops"], "×"),
                           dv("ratio", [h + ".usable_tib", n + ".usable_tib"], "×")])
    return f"""
<section id="tiers" class="story">
  <div class="wrap">
    <p class="kicker">NVMe and hard drives</p>
    <h2>The same tests on both tiers</h2>
    <p class="who">The five SATA bays ran the NVMe campaign's storage suite unchanged: same code, same 5-wide ZFS layouts, same Protocol&nbsp;B windows.</p>
    <div class="rec">
      <p class="rec-h">Recommended</p>
      <p class="rec-pick">ZFS RAIDZ2 across the five 28&nbsp;TB drives as a second pool for bulk data and backups · primarycache at least <span class="mono">metadata</span> · nothing latency-sensitive</p>
      <ul>
        <li>{m(HZ2 + '.usable_tib', 'tib', 'TiB')} usable, {st(T(HZ2, SEQR1), 'bw_gbps', 'gbps', 'GB/s')} single-stream reads and {st(T(HZ2, SEQW), 'bw_gbps', 'gbps', 'GB/s')} sustained writes.</li>
        <li>4K random reads run at {st(T(HZ2, R4R), 'iops', 'iops', 'IOPS')}, against {st(T(ZM('stage2-raidz2-full'), R4R), 'iops', 'iops', 'IOPS')} on NVMe RAIDZ2. That gap is why VMs and indexes stay on NVMe.</li>
        <li>Never use the stripe for data: it has no redundancy and is shown only as the ceiling.</li>
      </ul>
    </div>
    <div class="grid2">
      {c1}
      {c2}
    </div>
    <h3>NVMe ahead by</h3>
    {table(["Layout", "Seq read 1M", "Seq write 1M", "4K read", "4K write", "HDD capacity vs NVMe"], ratio_rows)}
    <p class="note">Ratios are NVMe ÷ hard drive on the cells charted above; the last column is hard drive ÷ NVMe usable capacity.</p>
    <h3>Both tiers, primarycache=metadata</h3>
    {table(["Layout", "Tier", "TiB", "Seq R ×1 job", "Seq R ×4", "Seq W ×4", "4K R IOPS", "4K W IOPS", "Mixed 70/30", "Sync 16K"], rows, "data dense")}
    <h3>Hard-drive operations</h3>
    {table(["Measured on the five hard drives", "Result"], hdd_ops_rows(), "data")}
    <p class="note">Run on {esc(DATA["hdd_extra"]["measured"])} against a RAIDZ1 pool holding {m('hdd_extra.allocated_tb', 'plain', 'TB')} (raw). Scrub and resilver times grow with the data stored; these are not full-pool times.</p>
    <h3>What this means</h3>
    <ul class="take">
      <li><b>Hard drives read best with one stream.</b> On every HDD layout one reader beat four: on RAIDZ1, {st(T(HZ1, SEQR1), 'bw_gbps', 'gbps', 'GB/s')} against {st(T(HZ1, SEQR), 'bw_gbps', 'gbps', 'GB/s')}. Parallel readers make the heads seek between streams.</li>
      <li><b>Parity costs the hard drives more than it costs NVMe.</b> HDD RAIDZ1 does {st(T(HZ1, R4R), 'iops', 'iops', 'IOPS')} 4K random reads, against {st(T(HST, R4R), 'iops', 'iops', 'IOPS')} on the stripe: a 16K zvol block is spread across the drives of a RAIDZ stripe, so one random read costs a seek on several drives.</li>
      <li><b>The NVMe write figures are post-cache.</b> Both tiers were preconditioned before measuring, so these are sustained rates. Bursts that fit in the NM790's cache write much faster (see <a href="#archive">Media and file archive</a>).</li>
    </ul>
    <h3>What the data does not support</h3>
    <ul class="gaps">
      <li>Sync-write figures on the hard drives are marked <b>unverified</b> (drive write cache on; flush-to-media not proven). Don't read them as hard drives beating NVMe on sync writes.</li>
    </ul>
  </div>
</section>"""


def story_ai():
    models = [("20b", "GPT-OSS 20B", "gpt-oss-20b-mxfp4"),
              ("120b", "GPT-OSS 120B", "gpt-oss-120b-mxfp4"),
              ("mg15", "Muse Glimmer 1.5 30B", "muse-glimmer-1.5-30b"),
              ("q122", "Qwen3.5-122B-A10B", "qwen3.5-122b-a10b-q4km")]
    c1 = chart("c-ai-decode", "bar", "Decode speed at depth zero (tg128)",
               [label for _, label, _ in models],
               [series("Vulkan", [inference_path(key, "tg128") for key, _, _ in models], VK_C)],
               "tok/s", "llama-bench with weights on NVMe and models loaded with -lm none.",
               horizontal=True)
    depths = (0, 4096, 16384, 32768)
    c2 = chart("c-ai-depth", "line", "Decode speed as context fills (tg128)",
               ["0", "4k", "16k", "32k"],
               [series(label, [inference_path(key, "tg128", depth) for depth in depths], MODEL_C[color])
                for key, label, color in models],
               "tok/s", "Vulkan with an f16 KV cache at each context depth.")
    g_b, g_z = AI("gemma-4-26b-a4b-q4km", "HIP", "btrfs"), AI("gemma-4-26b-a4b-q4km", "HIP", "zfs")
    s_b, s_z = AI("smoke-qwen3-0.6b-q8", "HIP", "btrfs"), AI("smoke-qwen3-0.6b-q8", "HIP", "zfs")
    pool_rows = [
        [MODEL_NAMES["gemma-4-26b-a4b-q4km"], "btrfs raid5 · cold", m(g_b + ".load.model_load_s", "s", "s"), m(g_b + ".pp512_card", "toks"), m(g_b + ".tg128_card", "toks")],
        ["", "ZFS RAIDZ1 · ARC cold", m(g_z + ".load.model_load_s", "s", "s"), m(g_z + ".pp512_card", "toks"), m(g_z + ".tg128_card", "toks")],
        [MODEL_NAMES["smoke-qwen3-0.6b-q8"], "btrfs raid5 · cold", m(s_b + ".load.model_load_s", "s", "s"), m(s_b + ".pp512_card", "toks"), m(s_b + ".tg128_card", "toks")],
        ["", "ZFS RAIDZ1 · ARC cold", m(s_z + ".load.model_load_s", "s", "s"), m(s_z + ".pp512_card", "toks"), m(s_z + ".tg128_card", "toks")],
    ]
    return f"""
<section id="ai-box" class="story">
  <div class="wrap">
    <p class="kicker">Use case 1</p>
    <h2>Local AI and RAG box</h2>
    <p class="who">You want to run local LLMs, embeddings and a RAG index on the same box that stores the documents.</p>
    <div class="rec">
      <p class="rec-h">Recommended</p>
      <p class="rec-pick">ZFS RAIDZ1 across all five NVMe · models resident in memory · Vulkan for inference</p>
      <ul>
        <li>{m(RZ1 + '.usable_tib', 'tib', 'TiB')} usable and {st(T(RZ1, SEQR), 'bw_gbps', 'gbps', 'GB/s')} cold sequential reads for model files and documents.</li>
        <li>Keeps {m(DG('zfs-raidz1') + '.ratios.' + SEQR + '.degraded_pct_of_healthy', 'pct', '%')} of its read speed with a drive out, so the index stays usable during a failure.</li>
        <li>Once a model is loaded, the pool makes no difference to inference speed (table below), so choose the pool for storage reasons.</li>
      </ul>
    </div>
    <div class="grid2">
      {c1}
      {c2}
    </div>
    <h3>What this means</h3>
    <ul class="take">
      <li><b>Prompt and decode rates depend on the model.</b> See the <a href="#inference-retake">inference results</a> for rates through 32k cached tokens.</li>
      <li><b>Speculative decoding helps Glimmer.</b> The <a href="#dflash-server">DFlash server test</a> reports throughput and its output caveat.</li>
    </ul>
    <h3>Model loading across pools</h3>
    {table(["Model", "Loaded from", "Cold load", "pp512 tok/s", "tg128 tok/s"], pool_rows)}
    <h3>What the data does not support</h3>
    <ul class="gaps">
      <li>Vector-database IO was not benchmarked directly. Putting the index on NVMe, on a small-recordsize dataset or a zvol, follows from the random-IO results.</li>
    </ul>
  </div>
</section>"""


def story_vm():
    zl = [("raid10", R10), ("raid10+spare", R10S), ("raidz1", RZ1), ("raidz2", RZ2)]
    labels = [LAYOUT_NAMES[k] for k, _ in zl]

    def pub(base, test, field):
        t = D.resolve(DATA, T(base, test))
        return T(base, test) + "." + field if t.get("publishable") else None

    c = chart("c-vm-iops", "bar", "Small-block IO on ZFS layouts (cold, IOPS)", labels,
              [series("Sync write 16K", [pub(b, SYNC, "iops") for _, b in zl], C1),
               series("Random write 4K", [pub(b, R4W, "iops") for _, b in zl], C2),
               series("Mixed 70/30 16K", [pub(b, MIX, "iops") for _, b in zl], C3)],
              "IOPS", "fio on zvols, primarycache=none. RAIDZ1 mixed 70/30 has no bar: its repeat runs disagreed.",
              log=True)
    rows = []
    for k, b in zl:
        rows.append([LAYOUT_NAMES[k], m(b + ".usable_tib", "tib"), st(T(b, SYNC), "iops", "iops", claim=False),
                     st(T(b, R4W), "iops", "iops", claim=False), st(T(b, R16W), "iops", "iops", claim=False),
                     st(T(b, MIX), "iops", "iops", claim=False)])
    rz1m, r10m = ZM("stage2-raidz1-full"), ZM("stage1-raid10-full")
    return f"""
<section id="vm-server" class="story alt">
  <div class="wrap">
    <p class="kicker">Use case 2</p>
    <h2>AI + VM server (Proxmox)</h2>
    <p class="who">You want VMs and containers with databases alongside the AI workloads.</p>
    <div class="rec">
      <p class="rec-h">Recommended</p>
      <p class="rec-pick">ZFS RAID10 on the four Gen4 ×1 drives for VM disks (zvols) · keep <span class="mono">sync</span> enabled</p>
      <ul>
        <li>Sync 16K writes, which databases and VM guests depend on, run at {st(T(R10, SYNC), 'iops', 'iops', 'IOPS')} on RAID10 against {st(T(RZ1, SYNC), 'iops', 'iops', 'IOPS')} on RAIDZ1.</li>
        <li>Mixed 70/30 IO reaches {st(T(R10, MIX), 'iops', 'iops', 'IOPS')}. The cost is capacity: {m(R10 + '.usable_tib', 'tib', 'TiB')} usable.</li>
        <li>If capacity matters more than sync speed, one RAIDZ1 pool with VM zvols also works ({m(RZ1 + '.usable_tib', 'tib', 'TiB')}).</li>
      </ul>
    </div>
    {c}
    {table(["Layout", "TiB", "Sync 16K", "Rand write 4K", "Rand write 16K", "Mixed 70/30"], rows)}
    <h3>What this means</h3>
    <ul class="take">
      <li><b>The ×1 slots don't slow small-block IO much.</b> One drive at ×4 does sync writes {dv('ratio', [T(X4, SYNC) + '.iops', T(X1, SYNC) + '.iops'], '×')} as fast as at ×1, against {dv('ratio', [T(X4, SEQR) + '.bw_gbps', T(X1, SEQR) + '.bw_gbps'], '×')} for sequential reads. VM responsiveness is drive-bound, not lane-bound.</li>
      <li><b>ARC metadata caching helps reads, not sync.</b> With <span class="mono">primarycache=metadata</span>, 4K random reads on RAID10 rise to {st(T(r10m, R4R), 'iops', 'iops', 'IOPS')}, but RAIDZ1 sync writes fall to {st(T(rz1m, SYNC), 'iops', 'iops', 'IOPS')}.</li>
      <li><b>No power-loss protection.</b> The NM790 has none, so never set <span class="mono">sync=disabled</span> on VM storage.</li>
    </ul>
    <h3>What the data does not support</h3>
    <ul class="gaps">
      <li>No SLOG device was tested, so there is no figure for RAIDZ1 + SLOG.</li>
      <li>The SATA hard-drive pools are no place for VM disks (see <a href="#tiers">NVMe and hard drives</a>): HDD RAIDZ1 does {st(T(HZ1, R4W), 'iops', 'iops', 'IOPS')} 4K random writes against {st(T(ZM('stage2-raidz1-full'), R4W), 'iops', 'iops', 'IOPS')} on NVMe RAIDZ1. Use them for backups of the VM pool.</li>
      <li>Random IO was measured on every layout, but ZFS ran on zvols and btrfs and mdadm on files, so it is compared within a stack, not ranked across the two.</li>
    </ul>
  </div>
</section>"""


def story_archive():
    arms = ["zfs-raidz1", "zfs-raidz2", "btrfs-raid10", "btrfs-raid5", "btrfs-raid6"]
    arm_label = {a["layout"]: a["arm"] for a in DATA["degraded_stage7"]}
    c = chart("c-degraded", "bar", "Read speed kept with one drive failed (% of healthy)",
              [arm_label[a] for a in arms],
              [series("Degraded seq read", [DG(a) + f".ratios.{SEQR}.degraded_pct_of_healthy" for a in arms], C1)],
              "%", "Stage 7: pool filled to 50 % with incompressible data, one member failed, sequential read 1M ×4 measured while degraded.",
              horizontal=True, max=100)
    c2 = chart("c-rebuild", "bar", "Time to rebuild onto a replacement drive (seconds)",
               [arm_label[a] for a in arms],
               [series("Rebuild wall time", [DG(a) + ".rebuild_wall_s" for a in arms], C1)],
               "s", "ZFS resilvers only allocated blocks. 50 % fill, idle pool.", horizontal=True)
    rows = []
    for a, base in [("zfs-raidz1", RZ1), ("zfs-raidz2", RZ2), ("btrfs-raid5", BR5), ("btrfs-raid6", BR6)]:
        g = DG(a)
        rows.append([arm_label[a], m(base + ".usable_tib", "tib"), st(T(base, SEQR), "bw_gbps", "gbps"),
                     m(DG(a) + '.ratios.' + SEQW + '.S1_healthy_gbps', 'gbps'), m(g + f".ratios.{SEQR}.degraded_pct_of_healthy", "pct", "%"),
                     m(g + ".rebuild_wall_s", "s", "s"), m(f"{T(base, SEQW)}.w_amp", "x", "×")])
    usb = "usb_sto13b"
    soak = "soak[layout=raidz1&test_id=SOAK-02_mixed_70r30w_16k_j4]"
    c1 = DATA["degraded_controls"]
    ctl1 = f"degraded_controls[replicate={c1[0]['replicate']}].ratios.{SEQW}.s4_over_s1_pct"
    ctl2 = f"degraded_controls[replicate={c1[1]['replicate']}].ratios.{SEQW}.s4_over_s1_pct"
    return f"""
<section id="archive" class="story">
  <div class="wrap">
    <p class="kicker">Use case 3</p>
    <h2>Media and file archive</h2>
    <p class="who">You want bulk storage for media, backups and shared files that survives drive failures.</p>
    <div class="rec">
      <p class="rec-h">Recommended</p>
      <p class="rec-pick">Bulk archive: ZFS RAIDZ2 on the five SATA hard drives · all-NVMe box: ZFS RAIDZ2 5-wide, or RAIDZ1 for the extra capacity · scrub monthly</p>
      <ul>
        <li>Hard-drive RAIDZ2: {m(HZ2 + '.usable_tib', 'tib', 'TiB')} and {st(T(HZ2, SEQR1), 'bw_gbps', 'gbps', 'GB/s')} single-stream reads, enough for media and backups. Its scrub, resilver and degraded-read times are in <a href="#tiers">NVMe and hard drives</a>; the charts below are NVMe.</li>
        <li>RAIDZ2: {m(RZ2 + '.usable_tib', 'tib', 'TiB')}, {st(T(RZ2, SEQR), 'bw_gbps', 'gbps', 'GB/s')} cold reads, and {m(DG('zfs-raidz2') + '.ratios.' + SEQR + '.degraded_pct_of_healthy', 'pct', '%')} of read speed with a drive out.</li>
        <li>RAIDZ1: {m(RZ1 + '.usable_tib', 'tib', 'TiB')} and {m(DG('zfs-raidz1') + '.ratios.' + SEQR + '.degraded_pct_of_healthy', 'pct', '%')} degraded, rebuilt in {dv('minutes', [DG('zfs-raidz1') + '.rebuild_wall_s'], 'min')}.</li>
      </ul>
    </div>
    <div class="grid2">
      {c}
      {c2}
    </div>
    {table(["Layout", "TiB", "Seq read GB/s", "Seq write (like for like), GB/s", "Degraded read", "Rebuild", "Write amp"], rows)}
    <p class="note">Sequential write here was measured the same way on every layout, on a half-full pool.</p>
    <h3>What this means</h3>
    <ul class="take">
      <li><b>ZFS keeps serving when a drive dies; btrfs parity doesn't.</b> btrfs raid5 drops to {m(DG('btrfs-raid5') + '.ratios.' + SEQR + '.degraded_pct_of_healthy', 'pct', '%')} of its read speed with a drive out and takes {dv('minutes', [DG('btrfs-raid5') + '.rebuild_wall_s'], 'min')} to rebuild.</li>
      <li><b>Big sustained writes slow down on these drives.</b> In a no-failure control the same write sequence returned {m(ctl1, 'pct', '%')} and {m(ctl2, 'pct', '%')} of its first sequential-write speed: the NM790 slows once its cache is spent. Plan large ingests with that in mind.</li>
      <li><b>Thermals are fine.</b> A one-hour mixed soak on RAIDZ1 held {m(soak + '.bw_gbps', 'gbps', 'GB/s')} steady with drives peaking at {m(soak + '.drive_temp_max_c', 'c', '°C')}.</li>
      <li><b>USB ingest.</b> Copying from a USB-attached NVMe into RAIDZ1 ran at {m(usb + '.read_mbps', 'mbps', 'MB/s')} and back out at {m(usb + '.write_mbps', 'mbps', 'MB/s')}. The enclosure fell back from UAS, so treat it as a floor.</li>
    </ul>
    <h3>What the data does not support</h3>
    <ul class="gaps">
      <li>File sharing was measured over NFS, rsync and scp on one 10GbE link (see <a href="#optimal">the recommended build</a>). SMB was not tested.</li>
      <li>Hard-drive scrub and resilver were timed at partial fill; a full pool takes longer.</li>
    </ul>
  </div>
</section>"""


def story_big():
    rows = []
    for model in ["deepseek-v31-ud-q2kxl", "kimi-k2-thinking-smol-iq1kt"]:
        for pool, lbl in [("btrfs", "btrfs raid5 · cold"), ("zfs", "ZFS RAIDZ1 · ARC cold")]:
            p = AI(model, "HIP", pool)
            rows.append([MODEL_NAMES[model] if pool == "btrfs" else "", lbl, m(p + ".load.model_load_s", "s", "s"),
                         m(p + ".pp512_card", "toks"), m(p + ".tg128_card", "toks")])
    kb, kz = AI("kimi-k2-thinking-smol-iq1kt", "HIP", "btrfs"), AI("kimi-k2-thinking-smol-iq1kt", "HIP", "zfs")
    return f"""
<section id="big-models" class="story alt">
  <div class="wrap">
    <p class="kicker">Use case 4</p>
    <h2>Models larger than memory</h2>
    <p class="who">You want to run frontier-size models by streaming weights from the NVMe pool.</p>
    <div class="rec no">
      <p class="rec-h">No recommendation</p>
      <p class="rec-pick">The data does not support streaming models for interactive use on this box.</p>
      <ul>
        <li>Decode stays between {m(kb + '.tg128_card', 'toks', 'tok/s')} and {m(AI('deepseek-v31-ud-q2kxl', 'HIP', 'btrfs') + '.tg128_card', 'toks', 'tok/s')} on every pool tested.</li>
        <li>Load time is where pools differ: Kimi K2 loads in {m(kb + '.load.model_load_s', 's', 's')} from btrfs and {m(kz + '.load.model_load_s', 's', 's')} from ZFS with <span class="mono">primarycache=all</span>.</li>
      </ul>
    </div>
    {table(["Model", "Loaded from", "Cold load", "pp512 tok/s", "tg128 tok/s"], rows)}
    <h3>What the data does not support</h3>
    <ul class="gaps">
      <li>ZFS was only tried with <span class="mono">primarycache=all</span> for streaming; <span class="mono">metadata</span> was not.</li>
    </ul>
  </div>
</section>"""


def avoid():
    return f"""
<section id="avoid" class="band">
  <div class="wrap">
    <h2>Layouts to avoid, and why</h2>
    <div class="grid3">
      <article class="card warn"><h3>btrfs raid5/6 for primary data</h3>
        <p>Fastest when healthy ({st(T(BR5, SEQR), 'bw_gbps', 'gbps', 'GB/s')}), but degraded reads fall to {m(DG('btrfs-raid5') + '.ratios.' + SEQR + '.degraded_pct_of_healthy', 'pct', '%')} and raid6 takes {dv('minutes', [DG('btrfs-raid6') + '.rebuild_wall_s'], 'min')} to rebuild. The upstream data write hole is unmitigated (<span class="mono">-m raid1c3</span> protects metadata only).</p></article>
      <article class="card warn"><h3>mdadm raid5/6 for VMs or databases</h3>
        <p>Fastest sequential writes ({st(T(MD5, SEQW), 'bw_gbps', 'gbps', 'GB/s')}), but 16K random writes collapse to {st(T(MD5, R16W), 'iops', 'iops', 'IOPS')} (raid5) and {st(T(MD6, R16W), 'iops', 'iops', 'IOPS')} (raid6). Fine for bulk sequential work only.</p></article>
      <article class="card warn"><h3>btrfs raid10 for single-stream reads</h3>
        <p>Reads only {st(T(BR10, SEQR), 'bw_gbps', 'gbps', 'GB/s')} cold, against {st(T(MD10, SEQR), 'bw_gbps', 'gbps', 'GB/s')} for mdadm raid10 on the same drives. The cause is not established.</p></article>
    </div>
  </div>
</section>"""


AXES = [
    ("capacity", "Capacity", None, "usable_tib", "TiB"),
    ("seqR", "Seq read 1M", SEQR, "bw_gbps", "GB/s"),
    ("seqW", "Seq write 1M", SEQW, "bw_gbps", "GB/s"),
    ("r4kR", "Rand read 4K", R4R, "iops", "IOPS"),
    ("r4kW", "Rand write 4K", R4W, "iops", "IOPS"),
    ("sync", "Sync write 16K", SYNC, "iops", "IOPS"),
]
REGIMES = [
    ("cold", "Cold (layout story)", [("zfs_stage12_cold", e) for e in DATA["zfs_stage12_cold"]] + [("fs_controls_cold", e) for e in DATA["fs_controls_cold"]]
     + [("hdd_cold", e) for e in DATA["hdd_cold"]]),
    ("metadata", "ZFS metadata ARC", [("zfs_stage12_metadata", e) for e in DATA["zfs_stage12_metadata"]] + [("hdd_metadata", e) for e in DATA["hdd_metadata"]]),
    ("warm", "Warm page cache (btrfs/mdadm)", [("fs_controls_warm", e) for e in DATA["fs_controls_warm"]]),
]


def explorer_data():
    out = {"axes": [{"key": k, "label": l, "unit": u} for k, l, _, _, u in AXES], "regimes": []}
    for rid, rlabel, recs in REGIMES:
        configs = []
        for sec, e in recs:
            base = f"{sec}[layout_full={e['layout_full']}]"
            vals, srcs, notes = {}, {}, {}
            for k, _, test, field, _ in AXES:
                if test is None:
                    path = f"{base}.{field}"
                    vals[k] = D.resolve(DATA, path)
                    srcs[k] = path
                    continue
                t = D.resolve(DATA, T(base, test))
                path = f"{T(base, test)}.{field}"
                if t.get("publishable"):
                    vals[k] = D.resolve(DATA, path)
                    srcs[k] = path
                else:
                    vals[k] = None
                    srcs[k] = path
                    notes[k] = "unverified" if t.get("unverified") else ("repeat runs disagreed" if t.get("provisional") else "non-steady")
            configs.append({"id": f"{rid}:{e['layout_full']}", "label": LAYOUT_NAMES.get(e["layout"], e["layout"]),
                            "layout_full": e["layout_full"], "base": base, "values": vals, "src": srcs, "notes": notes})
        out["regimes"].append({"id": rid, "label": rlabel, "configs": configs})
    return out


def explorer():
    return """
<section id="explore" class="band">
  <div class="wrap">
    <h2>Compare tested layouts</h2>
    <p class="lede">Pick a cache regime and up to four layouts. Only configurations that were measured are listed, and every point is a sealed value; nothing on this chart can be edited.</p>
    <div class="ex" id="explorer">
      <fieldset class="ex-regime"><legend>Cache regime</legend><div id="ex-regimes"></div></fieldset>
      <fieldset class="ex-layouts"><legend>Layouts (max 4)</legend><div id="ex-configs"></div></fieldset>
      <div class="ex-chart"><canvas id="ex-radar" role="img" aria-label="Radar of the selected tested layouts"></canvas></div>
      <p class="cap" id="ex-cap">Each axis is scaled so 100 % is the best tested value in the selected regime. Hover a point for its measured value. A gap means that figure is non-steady, unverified or had repeat runs that disagreed and is not plotted. The HDD entries are the SATA hard-drive pools.</p>
      <div id="ex-table"></div>
      <p class="note">Compare random and sync IO within a stack only: ZFS ran on zvols, btrfs and mdadm on files. For sequential writes across ZFS and btrfs, use the like-for-like figures in <a href="#archive">Media and file archive</a> (same fill, same protocol); the cold cells here caught the drives in different write states. Warm figures measure the page cache, not the array.</p>
    </div>
  </div>
</section>"""


def storage_tables():
    cols = [("STO-01_seq_read_1M_j4", "bw_gbps", "gbps", "Seq R"), ("STO-01_seq_write_1M_j4", "bw_gbps", "gbps", "Seq W"),
            (R4R, "iops", "iops", "4K R"), (R4W, "iops", "iops", "4K W"), (R16W, "iops", "iops", "16K W"),
            (MIX, "iops", "iops", "Mixed"), (SYNC, "iops", "iops", "Sync 16K")]
    blocks = []
    for sec, title in [("zfs_stage12_cold", "ZFS · cold (primarycache=none)"), ("fs_controls_cold", "btrfs and mdadm · cold"),
                       ("zfs_stage12_metadata", "ZFS · primarycache=metadata"), ("fs_controls_warm", "btrfs and mdadm · warm (page cache)"),
                       ("hdd_cold", "SATA hard drives · ZFS cold (primarycache=none)"), ("hdd_metadata", "SATA hard drives · ZFS primarycache=metadata")]:
        rows = []
        for e in DATA[sec]:
            base = f"{sec}[layout_full={e['layout_full']}]"
            r = [LAYOUT_NAMES.get(e["layout"], e["layout"]), m(base + ".usable_tib", "tib")]
            for test, field, kind, _ in cols:
                r.append(st(T(base, test), field, kind, claim=False) if test in e["tests"] else "—")
            rows.append(r)
        blocks.append(f"<h3>{esc(title)}</h3>" + table(["Layout", "TiB"] + [f"{c[3]}<br><small>{'GB/s' if c[2] == 'gbps' else 'IOPS'}</small>" for c in cols], rows, "data dense"))
    return f"""
<section id="data" class="band">
  <div class="wrap">
    <h2>All storage results</h2>
    <details><summary>Show every published storage case (six tables)</summary>
    {''.join(blocks)}
    </details>
  </div>
</section>"""


def limits():
    g = "".join(f"<tr><td>{esc(x['item'])}</td><td>{esc(x['status'])}</td></tr>" for x in DATA["not_yet_measured"])
    return f"""
<section id="limits" class="band alt">
  <div class="wrap">
    <h2>Limits of these results</h2>
    <div class="tbl"><table class="data"><thead><tr><th>Not covered</th><th>Note</th></tr></thead><tbody>{g}</tbody></table></div>
  </div>
</section>"""


def ext_src(sid):
    s = D.resolve(DATA, f"{EXT}.llm_sources.[id={sid}]")
    return f'<a href="{esc(s["url"])}" title="{esc(s["conditions"])}">{esc(s["name"])}</a>'


def inference_retake(heading, data_dir, table_class):
    retake = DATA["vulkan_retest"]["inference_retake"]

    models = {"20b": "GPT-OSS 20B MXFP4", "120b": "GPT-OSS 120B MXFP4",
              "mg15": "Muse Glimmer 1.5 30B INT4-Q4_K", "q122": "Qwen3.5-122B-A10B Q4_K_M"}
    chosen = []
    for model, label in models.items():
        for depth in (0, 4096, 16384, 32768):
            pp = m(inference_path(model, "pp512", depth), "toks")
            tg = m(inference_path(model, "tg128", depth), "toks")
            chosen.append([label, f"{depth:,}", f"{pp} / {tg}"])

    return (
        f'<h3 id="inference-retake">{heading}</h3>\n'
        f"<p>Measured {esc(retake['date'])} on the N5 MAX with llama.cpp {esc(retake['release'][0])} and "
        "Mesa/RADV 26.3.2. The chosen configuration uses Vulkan, the read-only NVMe model mount and "
        '<code>-lm none</code>. See the <a href="#ai-software">software release record</a>.</p>\n'
        f"<p>{esc(retake['os'])} on Proxmox {esc(retake['proxmox'])}, kernel {esc(retake['kernel'])}, "
        f"pve-firmware {esc(retake['pve_firmware'])}, VBIOS {esc(retake['vbios'])}. "
        "Full GPU offload, flash attention, f16 KV, batch 2,048, microbatch 512, eight threads and "
        "<code>RADV_PERFTEST</code> unset. Each row averages two passes with two internal repetitions per cell.</p>\n"
        "<p><strong>Chosen configuration</strong> (pp512 / tg128, tok/s).</p>\n"
        + table(["Model", "Cached tokens", "Prompt / generation"], chosen, table_class)
        + f'\n<p><a href="{data_dir}/vulkan-retest.json">Per-pass samples and exact parameters</a>.</p>'
    )


def matched_models(heading, table_class):
    rows = []
    for depth in (0, 4096, 16384, 32768):
        row = [f"{depth:,}"]
        for model in ("q27", "mg15"):
            path = f"vulkan_retest.inference_retake.matched_models.results.[model={model}&depth={depth}"
            row.append(f"{m(path + '&metric=pp512].tps', 'toks')} / {m(path + '&metric=tg128].tps', 'toks')}")
        rows.append(row)

    return (
        f'<h3 id="matched-models">{heading}</h3>\n'
        "<p>We reran the former LocalAI model, Qwen3.8-27B UD-Q4_K_XL, and Muse Glimmer 1.5 30B "
        "INT4-Q4_K on the same b13548 Vulkan stack, with f16 KV and NVMe <code>-lm none</code>. "
        "Two interleaved passes used two internal repetitions per cell. Prompt throughput was similar at "
        "depth zero. Glimmer decoded faster at every tested depth.</p>\n"
        "<p><strong>llama-bench</strong> (pp512 / tg128, tok/s).</p>\n"
        + table(["Cached tokens", "Qwen3.8-27B", "Muse Glimmer 1.5 30B"], rows, table_class)
    )


def dflash_server(heading, data_dir, table_class):
    path = "vulkan_retest.dflash.results.[draft_max=5"
    greedy = m(path + "&temperature=0.0].tps", "toks")
    sampled = m(path + "&temperature=0.7].tps", "toks")
    return (
        f'<h3 id="dflash-server">{heading}</h3>\n'
        "<p>We measured Glimmer 1.5 30B with its DFlash draft model in llama-server b13548 on the NVMe Vulkan setup. "
        "The server used one slot, a 65,536-token context, flash attention, q8_0 KV and the vision projector loaded. "
        "The test used six fixed text prompts, 768 generated tokens, two passes per temperature and seed 42. "
        "Throughput divides total generated tokens by total server-reported generation time. "
        "The five-token draft limit produced the highest measured throughput.</p>\n"
        + table(["Configuration", "Temperature 0 (tok/s)", "Temperature 0.7 (tok/s)"],
                [["DFlash, 5 draft tokens", greedy, sampled]], table_class)
        + "\n<p>Greedy output differed from the draft-off runs. "
        "As of December 20, LocalAI runs Glimmer on b13548 with a four-token DFlash draft limit. "
        f'<a href="{data_dir}/vulkan-retest.json">Per-request timing and acceptance data</a>.</p>'
    )


def competitive_tables(table_class):
    blocks = []
    for model, key in [("gpt-oss-20b-mxfp4", "20b"), ("gpt-oss-120b-mxfp4", "120b")]:
        rows = [["<b>N5 MAX (this page)</b>", "Vulkan (RADV)",
                 m(inference_path(key, "pp512"), "toks"), m(inference_path(key, "tg128"), "toks"),
                 "December 20 inference test"]]
        for rec in DATA[EXT]["llm"]:
            if rec["model"] != model:
                continue
            path = f"{EXT}.llm.[id={rec['id']}]"
            rows.append([esc(rec["label"]), esc(rec["backend"]), m(path + ".pp512", "toks"), m(path + ".tg128", "toks"),
                         ext_src(rec["src"]) + ' <span class="tag">external</span>'])
        blocks.append(f"<h3>{MODEL_NAMES[model]}</h3>" +
                      table(["Machine", "Backend", "Prompt pp512 (tok/s)", "Decode tg128 (tok/s)", "Source"], rows, table_class))
    return "".join(blocks)


def competitive():
    return f"""
<section id="competitive" class="band alt">
  <div class="wrap">
    <h2>Competitive analysis</h2>
    <p class="lede">GPT-OSS on the N5 MAX compared with the Ryzen AI Max+ 395 Framework Desktop.</p>
    <p class="note"><b>External benchmarks, not run by us.</b> Rows marked <span class="tag">external</span> are copied as published from the linked sources (retrieved {esc(DATA[EXT]['retrieved'])}) and are in <a href="data/external.json">external.json</a>. Only rows with the same model, quantisation and llama-bench tests as ours (pp512, tg128) are tabled; drivers, llama.cpp builds and flags differ between sources.
      Our December run used full GPU offload, flash attention and an f16 KV cache. See <a href="#ai-software">software versions</a>.</p>
    {competitive_tables("data comparison")}
    {inference_retake("December 20 inference retake", "data", "data")}
    {matched_models("Glimmer and Qwen on the same stack", "data")}
    {dflash_server("Glimmer with DFlash", "data", "data")}
  </div>
</section>"""


def conclusion():
    return f"""
<section id="conclusion" class="band">
  <div class="wrap">
    <h2>Conclusion</h2>
    <p class="lede"><strong>A remarkably powerful system in a small, quiet footprint.</strong> We found the N5 MAX to be one box that can serve as both a capable NAS and a local-AI machine.</p>
    <p>With a generous storage allocation it goes well beyond a typical five-bay NAS: five M.2 slots sit beside the five 3.5″ bays, for ten drive bays in all, and we know of nothing this size that matches it. Its 128&nbsp;GB of unified memory makes it far more capable than other NAS appliances.</p>
    <p>Even with that much memory and storage capacity, it costs well under most 128&nbsp;GB systems of comparable capability, and about the same as other Strix Halo machines that have no drive bays. For anyone weighing a Strix Halo system for inference and a separate NAS for storage, combining the two is the obvious move. The memory given over to storage is more than repaid by local models that can search a very large body of your own data where it lives.</p>
    <p>Businesses and organizations increasingly need exactly this kind of local AI system, and the N5 MAX meets that need.</p>
    <p class="note">Price comparison: US prices seen in December 2026, drives not included. Prices are moving quickly.</p>
    <ul class="take">
      <li><b>Local AI that fits on a shelf.</b> 128&nbsp;GB of unified memory runs 120B-class mixture-of-experts models at interactive speed: gpt-oss-120b decodes at {m(inference_path('120b', 'tg128'), 'toks', 'tok/s')} and Qwen3.5-122B-A10B at {m(inference_path('q122', 'tg128'), 'toks', 'tok/s')}.</li>
      <li><b>A real NAS in the same box.</b> Five NVMe slots give {m(RZ1 + '.usable_tib', 'tib', 'TiB')} of RAIDZ1 flash at {st(T(RZ1, SEQR), 'bw_gbps', 'gbps', 'GB/s')} cold reads, and the five 3.5″ bays add {m(HZ2 + '.usable_tib', 'tib', 'TiB')} of RAIDZ2 hard-drive capacity beside it.</li>
      <li><b>It survives failures.</b> RAIDZ1 kept {m(DG('zfs-raidz1') + '.ratios.' + SEQR + '.degraded_pct_of_healthy', 'pct', '%')} of its read speed with a drive pulled, and RAIDZ2 rebuilt in {dv('minutes', [DG('zfs-raidz2') + '.rebuild_wall_s'], 'min')}.</li>
      <li><b>It moves data at 10GbE.</b> iperf3 reached {m(NET + '.headline.best_toward_n5_gbit_s', 'gbps', 'Gbit/s')} toward the box.</li>
      <li><b>Build it as two pools.</b> ZFS RAIDZ1 on the NVMe for models, VMs and working data, ZFS RAIDZ2 on the hard drives for bulk and backups: <a href="#optimal">the recommended build</a>.</li>
    </ul>
  </div>
</section>"""


def downloads():
    return """
<section id="downloads" class="band">
  <div class="wrap">
    <h2>Downloads and other views</h2>
    <ul class="dl">
      <li><a href="report/N5-MAX-final-report.pdf">Final report (PDF)</a>: the print edition with evidence tables.</li>
      <li><a href="report/">Final report (HTML print edition)</a></li>
      <li><a href="data/sealed-metrics.json">sealed-metrics.json</a> for campaign metrics, <a href="data/vulkan-retest.json">vulkan-retest.json</a> for AI retest measurements, and <a href="data/external.json">external.json</a> for rated specs and other publications' figures.</li>
      <li><a href="matrix/">Campaign matrix</a>: run status and timestamps, not results.</li>
      <li><a href="telemetry-viz/">M.2 telemetry lab</a>: playback of early stage-1 runs and synthetic <b>DEMO</b> data, not results.</li>
    </ul>
  </div>
</section>"""


def page():
    body = "".join([hero(), tldr(), hardware(), methodology(), optimal(), story_ai(), story_vm(), story_archive(), story_big(), tiers(), avoid(),
                    explorer(), storage_tables(), competitive(), limits(), conclusion(), downloads()])
    payload = {"charts": CHARTS, "explorer": explorer_data()}
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="en" data-brand="reckless">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Comprehensive N5 MAX Benchmark · Reckless Systems</title>
  <meta name="description" content="Minisforum N5 MAX benchmark results organised by use case: local AI and RAG, AI + VM server, media archive, bulk storage on the SATA hard-drive bays, and models larger than memory. NVMe vs HDD tiers compared, and a recommended two-pool build, from sealed measurements." />
  <!-- Generated by scripts/site/build.py from data/sealed-metrics.json. Do not edit by hand. -->
  <link rel="stylesheet" href="css/theme.css" />
  <link rel="stylesheet" href="css/results.css" />
  <script src="js/theme.js"></script>
  <script src="js/vendor/chart.umd.min.js" defer></script>
  <script src="js/results-charts.js" defer></script>
</head>
<body>
  <nav class="nav" aria-label="Sections">
    <div class="wrap nav-in">
      <a class="brand" href="#top"><img class="logo logo-light" src="media/brand/reckless-systems-logo-colour.svg" alt="Reckless Systems" width="34" height="34"><img class="logo logo-dark" src="media/brand/reckless-systems-logo-white.svg" alt="Reckless Systems" width="34" height="34"><span>{TITLE}</span></a>
      <div class="links">
        <a href="#verdict">Summary</a>
        <a href="#hardware">Hardware</a>
        <a href="#method">Method</a>
        <a href="#optimal">Build</a>
        <a href="#ai-box">Local AI</a>
        <a href="#vm-server">AI + VMs</a>
        <a href="#archive">Archive</a>
        <a href="#big-models">Big models</a>
        <a href="#tiers">NVMe vs HDD</a>
        <a href="#explore">Compare</a>
        <a href="#competitive">Competition</a>
        <a href="#limits">Limits</a>
        <a href="#conclusion">Conclusion</a>
        <a href="#downloads">PDF &amp; data</a>
      </div>
      <div class="theme-toggle" data-theme-toggle role="group" aria-label="Color theme">
        <button type="button" data-theme-value="light">Light</button>
        <button type="button" data-theme-value="dark">Dark</button>
      </div>
    </div>
  </nav>
{body}
  <footer class="foot"><div class="wrap">
    <p>Generated {esc(DATA['page']['generated_utc'])} at Bitcoin block {m('page.block_height', 'id')} · experiments run {esc(DATA['meta']['experiments']['first'])} to {esc(DATA['vulkan_retest']['inference_retake']['date'])} · drive labels SN1–SN5 only</p>
    <p>© 2026 Reckless Systems</p>
  </div></footer>
  <script type="application/json" id="n5-data">{blob}</script>
</body>
</html>
"""


def main():
    out = page()
    with open(REPORT, encoding="utf-8") as fh:
        report = fh.read()
    before, remainder = report.split("<!-- vulkan-retest:start -->", 1)
    _, after = remainder.split("<!-- vulkan-retest:end -->", 1)
    report_section = "\n".join([
        inference_retake("4.1 December 20 inference results", "../data", "cmp"),
        matched_models("4.2 Glimmer and Qwen on the same stack", "cmp"),
        dflash_server("4.3 Glimmer with DFlash", "../data", "cmp"),
    ])
    report_out = f"{before}<!-- vulkan-retest:start -->\n{report_section}\n<!-- vulkan-retest:end -->{after}"
    before, remainder = report_out.split("<!-- ai-software:start -->", 1)
    _, after = remainder.split("<!-- ai-software:end -->", 1)
    software_section = ai_software("../data", "cmp")
    report_out = f"{before}<!-- ai-software:start -->\n{software_section}\n<!-- ai-software:end -->{after}"
    before, remainder = report_out.split("<!-- current-competitive:start -->", 1)
    _, after = remainder.split("<!-- current-competitive:end -->", 1)
    report_out = f"{before}<!-- current-competitive:start -->\n{competitive_tables('cmp')}\n<!-- current-competitive:end -->{after}"
    if "--check" in sys.argv:
        cur = open(OUT, encoding="utf-8").read()
        if cur != out:
            print("index.html is stale: run python3 scripts/site/build.py", file=sys.stderr)
            return 1
        if report != report_out:
            print("Generated report sections are stale: run python3 scripts/site/build.py", file=sys.stderr)
            return 1
        print("index.html and the generated report sections match the benchmark data")
        return 0
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(out)
    if report != report_out:
        with open(REPORT, "w", encoding="utf-8") as fh:
            fh.write(report_out)
    print(f"wrote {OUT} ({len(out)} bytes, {len(CHARTS)} charts)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
