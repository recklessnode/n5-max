#!/usr/bin/env python3
"""Build index.html for the N5 MAX results site from the benchmark data files.

Every measured number on the page is a lookup (``m`` / ``st`` / ``dv``) into the benchmark data and is
emitted as <span class="m" data-src=...> so tests can re-resolve it. Charts and the layout explorer are fed
from the same lookups (embedded JSON); the browser never computes or accepts a value of its own.

Usage: python3 scripts/site/build.py [--check]
  --check  rebuild in memory and fail if the generated HTML differs (CI / tests).
"""
import hashlib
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
EXT = "external"
NET = "net_10gbe"
NET_SEND = NET + ".paths.[id=access-lan].cases.[id=NET-06&client_role=client].directions.[sut_role=sender].goodput_gbit_s"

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
    "gpt-oss-20b-mxfp4": "GPT-OSS 20B MXFP4",
    "gemma-4-26b-a4b-q4km": "Gemma 4 26B-A4B Q4_K_M",
    "qwen3.8-27b-ud-q4kxl": "Qwen3.8-27B dense Q4_K_XL",
    "qwen3.8-27b-ud-q8kxl": "Qwen3.8-27B dense Q8_K_XL",
    "gpt-oss-120b-mxfp4": "GPT-OSS 120B MXFP4",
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


BETTER = {"higher": "↑ Higher is better", "lower": "↓ Lower is better"}


def ranked(labels, sers, better):
    """Order chart rows best first by the first series; for a line chart (labels=None) order the series themselves."""
    sign = -1 if better == "higher" else 1

    def key(v):
        return (v is None, 0 if v is None else sign * v)

    if labels is None:
        return None, sorted(sers, key=lambda x: key(x["values"][0]))
    order = sorted(range(len(labels)), key=lambda i: key(sers[0]["values"][i]))
    return [labels[i] for i in order], [
        {**x, "values": [x["values"][i] for i in order], "src": [x["src"][i] for i in order]} for x in sers]


def chart(cid, ctype, title, labels, sers, unit, caption, *, better, label_heading="Layout", **opts):
    if opts.get("x_values"):
        _, sers = ranked(None, sers, better)
    else:
        labels, sers = ranked(labels, sers, better)
    CHARTS.append({"id": cid, "type": ctype, "title": title, "labels": labels, "series": sers, "unit": unit,
                   "better": better, **opts})
    kind = {"GB/s": "gbps", "IOPS": "iops", "tok/s": "toks", "%": "pct", "s": "s", "min": "plain"}[unit]
    rows = [[esc(label), *[m(x["src"][i], kind) for x in sers]] for i, label in enumerate(labels)]
    headings = [label_heading, *[f'{x["label"]} ({unit})' for x in sers]]
    return (f'<figure class="chart"><figcaption id="{cid}-title">{esc(title)} '
            f'<span class="better">{BETTER[better]}</span></figcaption>'
            f'<div class="chart-box"><canvas id="{cid}" role="img" aria-labelledby="{cid}-title" '
            f'aria-describedby="{cid}-notes"></canvas></div>'
            f'<p class="cap" id="{cid}-notes">{caption}</p>'
            f'<details class="chart-data"><summary>Data <span class="sr-only">for {esc(title)}</span></summary>'
            f'{table(headings, rows, caption=title)}</details></figure>')


def reading(text):
    """The plain-language summary every section opens with: what the numbers mean and what to take from them."""
    return f'<div class="reading"><p class="reading-h">How to read this</p><p>{text}</p></div>'


def table(head, rows, cls="data", *, caption=None):
    name = caption or " / ".join(head[:2])
    h = "".join(f'<th scope="col">{c}</th>' for c in head)
    def cell(i, value):
        if i == 0 and value:
            return f'<th scope="row" data-label="{esc(head[i])}">{value}</th>'
        return f'<td data-label="{esc(head[i])}">{value}</td>'

    b = "".join("<tr>" + "".join(cell(i, c) for i, c in enumerate(r)) + "</tr>" for r in rows)
    return (f'<div class="tbl" role="region" aria-label="{esc(name)}"><table class="{cls}">'
            f'<caption class="sr-only">{esc(name)}</caption><thead><tr>{h}</tr></thead>'
            f'<tbody>{b}</tbody></table></div>')


# Chart series name theme.css tokens (resolved per light/dark theme in js/results-charts.js), never hex.
# Layout colours (--raid10, --raidz1, ...) are reserved for layouts; metrics, backends and models use these.
C1, C2, C3 = "--chart-1", "--chart-2", "--chart-3"  # copper = the emphasised series, then neutrals
VK_C = "--ai-vulkan"
NV, NV_S, HD, HD_S = "--tier-nvme", "--tier-nvme-soft", "--tier-hdd", "--tier-hdd-soft"  # NVMe vs hard-drive tiers
MODEL_C = {"gpt-oss-20b-mxfp4": "--model-1", "gpt-oss-120b-mxfp4": "--model-2",
           "muse-glimmer-1.5-30b": "--model-3", "qwen3.5-122b-a10b-q4km": "--model-4"}  # same as the report


# ---------------------------------------------------------------- sections
TITLE = "Comprehensive N5 MAX Benchmark"


def spec(sid, kind, unit=""):
    """a rated (manufacturer or standard) figure from data/external.json, linked to its source"""
    path = f"{EXT}.specs.[id={sid}]"
    rec = D.resolve(DATA, path)
    return (f'{m(path + ".value", kind, unit)}<a class="src" href="{esc(rec["url"])}" '
            f'aria-label="Source for {esc(sid.replace("-", " "))}" title="{esc(rec["source"])}">↗</a>')


def inference_path(model, metric, depth=0):
    if model in ("mg15", "q27"):
        return f"vulkan_retest.inference_retake.matched_models.results.[model={model}&depth={depth}&metric={metric}].tps"
    return f"vulkan_retest.inference_retake.results.[model={model}&medium=NVMe&load=none&depth={depth}&metric={metric}].tps"


PRODUCT_URL = "https://www.minisforum.com/products/minisforum-n5-max-ai-nas"
# The jobs we bought and tested the box for: (section, job, story, answer).
STORIES = [
    ("ai-box", "Private AI on my own files", "“I want to run capable models at home and let them work with my documents, without sending anything to a cloud.”",
     "<b>Yes.</b> 120B-class models run faster than you can read. Keep them on an NVMe RAIDZ1 pool."),
    ("vm-server", "A home server for VMs", "“I want the same box to run Proxmox, a few virtual machines and their databases.”",
     "<b>Yes, with the right layout.</b> RAIDZ1 is fine for light use. Choose NVMe RAID10 for busy databases."),
    ("archive", "Media and backups", "“I want one place for my media, files and backups that survives a dead drive.”",
     "<b>Yes.</b> Put them on the five hard drives in RAIDZ2, which can lose two."),
    ("big-models", "Models bigger than memory", "“I want to run the very largest models by streaming them from fast storage.”",
     "<b>No.</b> They load, but answers come too slowly to use."),
]


def asset(rel):
    """URL with a content hash, so a cached old file is never used with a newer page."""
    with open(os.path.join(D.ROOT, rel), "rb") as fh:
        return f"{rel}?v={hashlib.sha256(fh.read()).hexdigest()[:10]}"


def hero():
    return f"""
<header class="hero" id="top">
  <div class="wrap">
    <div class="intro">
    <p class="eyebrow">Hardware review · Minisforum N5 MAX</p>
    <h1>{TITLE.replace("N5 MAX", "<span>N5 MAX</span>")}</h1>
    <p class="sub">The <a href="{PRODUCT_URL}">Minisforum N5 MAX</a> is a small desktop NAS that is also built to run AI models locally. It pairs an AMD Ryzen AI Max+ 395 and 128&nbsp;GB of memory, shared between processor and graphics, with five NVMe slots, five hard-drive bays and two 10GbE ports.</p>
    <p class="sub">We wanted to know whether one box could replace a separate AI machine, home server and NAS. We filled all ten drive bays and tested it on the four jobs below.</p>
    </div>
    <figure class="hero-photo"><img src="{asset("media/photos/n5-max-hero.jpg")}" width="1200" height="1200" alt="Front of the N5 MAX with its cover off, showing five hard-drive bays, status lights, a USB4 port and a USB-A port">
    <figcaption>Our N5 MAX with the front cover off, showing its five hard-drive bays.</figcaption></figure>
  </div>
</header>"""


def tldr():
    items = "".join(f'<li><h3><a href="#{anchor}">{job}</a></h3><p class="story-q">{story}</p><p>{answer}</p></li>'
                    for anchor, job, story, answer in STORIES)
    reads = "".join(
        f'<div><dt>{label}</dt><dd>{st(T(pool, test), "bw_gbps", "gbps", "GB/s")}</dd></div>'
        for label, pool, test in [("NVMe RAIDZ1", RZ1, SEQR), ("NVMe RAID10", R10, SEQR), ("Hard-drive RAIDZ2", HZ2, SEQR1)])
    decode = "".join(
        f'<div><dt>{label}</dt><dd>{m(inference_path(key, "tg128"), "toks", "tok/s")}</dd></div>'
        for label, key in [("GPT-OSS 20B", "20b"), ("GPT-OSS 120B", "120b"), ("Qwen3.5-122B", "q122")])
    return f"""
<section id="verdict" class="band">
  <div class="wrap">
    <h2>What we tested it for</h2>
    <ul class="stories">{items}</ul>
    <div class="readout">
      <div><p>AI answer speed <span class="better">{BETTER["higher"]}</span></p><dl>{decode}</dl></div>
      <div><p>Large-file reads <span class="better">{BETTER["higher"]}</span></p><dl>{reads}</dl></div>
    </div>
    <p>Our pick is two pools: NVMe for models and working files, hard drives for bulk and backups. See the <a href="#optimal">recommended build</a>.</p>
  </div>
</section>"""


def hardware():
    x = "hdd_extra."
    x1_link, x4_link = f"{EXT}.specs.[id=pcie4-x1].value", f"{EXT}.specs.[id=pcie4-x4].value"
    slots = [
        ["1 NVMe slot, PCIe Gen4 ×4 lanes", spec("pcie4-x4", "gbps", "GB/s"), st(T(X4, SEQR), "bw_gbps", "gbps", "GB/s")],
        ["4 NVMe slots, PCIe Gen4 ×1 lane each", spec("pcie4-x1", "gbps", "GB/s") + " each", st(T(X1, SEQR), "bw_gbps", "gbps", "GB/s")],
        ["5 SATA bays, sharing PCIe Gen3 ×2 lanes", m(TIER + ".uplink_spec_gbps", "gbps", "GB/s") + " shared",
         f"{m(x + 'all_five_read_gbps', 'gbps', 'GB/s')} across all five drives"],
        ["2 network ports, 10GbE", m(NET + ".line_rate_gbps", "gbps", "GB/s") + " each",
         f"{m(NET + '.headline.best_toward_n5_gbps', 'gbps', 'GB/s')} on one port"],
    ]
    rows = [
        ["Processor", "AMD Ryzen AI Max+ 395, 16 cores, with Radeon 8060S integrated graphics"],
        ["Memory", f"128&nbsp;GB LPDDR5X shared by the CPU and GPU, rated {spec('lpddr5x-bandwidth', 'gbps', 'GB/s')}"],
        ["NVMe drives", f"Five Lexar NM790 4&nbsp;TB, rated {spec('nm790-read', 'mbps', 'MB/s')} read and {spec('nm790-write', 'mbps', 'MB/s')} write"],
        ["Hard drives", f"Five Seagate Exos ST28000NM000C 28&nbsp;TB, 7200&nbsp;rpm, rated {spec('st28000nm000c-sustained', 'mbps', 'MB/s')} sustained"],
        ["Network", "Realtek RTL8127, tested one port at a time"],
    ]
    return f"""
<section id="hardware" class="band alt">
  <div class="wrap">
    <h2>Hardware configuration</h2>
    {reading(f"The link limit is the most a slot can carry; the measured column is the best sequential read we got through it. "
             f"Where the two are close, the slot is the bottleneck. The ×1 slots reach {dv('pct_of', [T(X1, SEQR) + '.bw_gbps', x1_link], '%')} of their limit, so a faster SSD would gain little there. "
             f"The ×4 slot reaches {dv('pct_of', [T(X4, SEQR) + '.bw_gbps', x4_link], '%')} and still has headroom, so put your fastest drive in it.")}
    {table(["Slot", "Link limit", "Best measured"], slots, "data stack", caption="Slots, link limits and measured rates")}
    {table(["Part", "Configuration under test"], rows, "data glance")}
  </div>
</section>"""


def env(key):
    return esc(DATA["environment"][key])


def ai_software(data_dir, table_class):
    rows = []
    for entry in DATA["environment"]["ai_software"]:
        rows.append([esc(entry["tool"]), f'<a href="{esc(entry["source"])}">{esc(entry["short"])}</a>', esc(entry["tests"])])
    return (
        '<h3 id="ai-software">AI software versions</h3>\n'
        + table(["Tool", "Version", "Used for"], rows, table_class)
        + f'\n<p class="note">Full version record: <a href="{data_dir}/environment.json">environment.json</a>.</p>'
    )


def methodology():
    return f"""
<section id="method" class="band">
  <div class="wrap">
    <h2>Testing methodology</h2>
    {reading("Storage results come as bandwidth (GB/s) for large files and operations per second (IOPS) for small ones. A media library cares about the first, VMs and databases about the second. "
             "Unless a table says otherwise, caches were off, so the numbers show what the drives do and not what memory hides. Everyday use with caching on will often feel faster.")}
    <ul class="method">
      <li><b>Storage.</b> We ran the same fio suite on every layout: 1M sequential reads and writes, 4K and 16K random I/O, a 70/30 read/write mix and 16K sync writes. ZFS random tests used zvols; btrfs and mdadm used files.</li>
      <li><b>Sustained writes.</b> We filled the ZFS pools before measuring, so their write speeds are what you get after the SSD’s fast cache runs out.</li>
      <li><b>Drive failure.</b> We half-filled each pool, took a drive out, measured reads, then timed the rebuild onto a replacement.</li>
      <li><b>Network.</b> We used iperf3 for raw throughput, then copied a real file over NFS, rsync and scp and verified its checksum.</li>
      <li><b>Local AI.</b> llama-bench reports two speeds. <b>pp512</b> is how fast the model reads a 512-token prompt. <b>tg128</b> is how fast it writes 128 tokens.</li>
      <li><b>Table marks.</b> <b>Non-steady</b> means throughput was still drifting during the run, so treat the figure as approximate. A dash means there is no reliable figure.</li>
      <li><b>Systems.</b> NVMe and model-loading tests: {env("image")}. Hard-drive operations and network tests: Proxmox VE, Linux 7.0.2-6-pve. Inference: Fedora 44 container on Proxmox, Linux 7.3.8-1-pve.</li>
      <li><b>Sources.</b> Hover over any figure to see its key in <a href="data/sealed-metrics.json">sealed-metrics.json</a>, <a href="data/vulkan-retest.json">vulkan-retest.json</a> or <a href="data/external.json">external.json</a>.</li>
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
        ["Network", "10GbE, one port", "MTU 1500", "Clients",
         f"{m(NET + '.headline.best_toward_n5_gbit_s', 'gbps', 'Gbit/s')} in · {m(NET_SEND, 'gbps', 'Gbit/s')} out"],
    ]
    return f"""
<section id="optimal" class="band alt">
  <div class="wrap">
    <h2>Recommended build</h2>
    {reading(f"Use NVMe for anything that needs quick small reads, and hard drives for bulk. Capacity is what is left after redundancy. "
             f"RAIDZ1 survives one failed drive and RAIDZ2 survives two. Every NVMe layout here outruns the network: RAIDZ1 reads {dv('ratio', [T(RZ1, SEQR) + '.bw_gbps', NET + '.line_rate_gbps'], '×')} what one 10GbE port can carry, "
             "so for file sharing, choose on capacity and safety and not on peak speed.")}
    {table(["Tier", "Hardware", "Layout", "Holds", "Measured"], rows, "data stack", caption="Recommended pools and measurements")}
    <h3>Why the work splits this way</h3>
    <ul class="take">
      <li><b>Random I/O belongs on NVMe.</b> On the same RAIDZ1 layout, NVMe does {dv('ratio', [T(nz1, R4R) + '.iops', T(HZ1, R4R) + '.iops'], '×')} the 4K random reads of the hard drives
        ({st(T(nz1, R4R), 'iops', 'iops', 'IOPS')} against {st(T(HZ1, R4R), 'iops', 'iops', 'IOPS')}).</li>
      <li><b>Long writes are close to a tie.</b> Once the SSD cache is spent, NVMe RAIDZ1 wrote {st(T(nz1, SEQW), 'bw_gbps', 'gbps', 'GB/s')} and hard-drive RAIDZ1 wrote {st(T(HZ1, SEQW), 'bw_gbps', 'gbps', 'GB/s')}, so backups lose little by landing on the hard drives.</li>
      <li><b>The hard drives hold far more.</b> Even with two drives of parity they give {m(HZ2 + '.usable_tib', 'tib', 'TiB')}, {dv('ratio', [HZ2 + '.usable_tib', RZ1 + '.usable_tib'], '×')} the NVMe RAIDZ1 pool.</li>
      <li><b>Leave metadata caching on for the hard drives.</b> It lifted 4K random reads on RAIDZ2 from {st(T(HC('raidz2'), R4R), 'iops', 'iops', 'IOPS')} to {st(T(HZ2, R4R), 'iops', 'iops', 'IOPS')}
        and 16K random writes from {st(T(HC('raidz2'), R16W), 'iops', 'iops', 'IOPS')} to {st(T(HZ2, R16W), 'iops', 'iops', 'IOPS')}.</li>
      <li><b>Give the hard drives two parity drives.</b> RAIDZ1 reads a single stream faster ({st(T(HZ1, SEQR1), 'bw_gbps', 'gbps', 'GB/s')} against {st(T(HZ2, SEQR1), 'bw_gbps', 'gbps', 'GB/s')}), but 28&nbsp;TB drives rebuild slowly and a backup pool should survive a second failure while they do.</li>
    </ul>
    {net_extra()}
  </div>
</section>"""


def hdd_ops_rows():
    x = "hdd_extra."
    return [
        ["One drive, outer to inner zone, sequential read", f"{m(x + 'per_drive.seq_outer_max_mbps', 'plain')} to {m(x + 'per_drive.seq_inner_min_mbps', 'plain', 'MB/s')}"],
        ["All five drives read at once, outer zone", m(x + "all_five_read_gbps", "gbps", "GB/s")],
        ["Scrub (HDD RAIDZ1)", f"{m(x + 'scrub.minutes', 'plain', 'minutes')}, {m(x + 'scrub.errors', 'count')} errors"],
        ["Resilver onto one drive (RAIDZ1)", m(x + "resilver.minutes", "plain", "minutes")],
        ["Sequential read with one drive offline, one job", m(x + "degraded.seq_j1_pct", "pct", "% of healthy")],
        ["NFS over 10GbE from the pool, read / write", f"{m(x + 'nfs.read_gbps', 'gbps')} / {m(x + 'nfs.write_gbps', 'gbps', 'GB/s')}"],
    ]


def net_extra():
    transfers = sorted(DATA["net_files"]["transfers"], key=lambda t: -t["gbytes_per_s"])
    rows = []
    for t in transfers:
        p = f"net_files.transfers.[id={t['id']}&role={t['role']}]"
        rows.append([t["tool"], "From the N5 MAX" if t["role"] == "n5-sends" else "To the N5 MAX",
                     m(p + ".gbytes_per_s", "gbps", "GB/s"), m(p + ".gbit_per_s", "gbps", "Gbit/s")])
    nfs_in = "net_files.transfers.[id=NET-08&role=n5-receives].gbytes_per_s"
    nfs_out = "net_files.transfers.[id=NET-08&role=n5-sends].gbytes_per_s"
    return f"""<h3>Copying a real file over 10GbE</h3>
    <p>One 31-gigabyte file, fastest first. Higher is better. The port itself carried {m(NET + '.headline.best_toward_n5_gbps', 'gbps', 'GB/s')} in iperf3, so expect a real copy to land well below the speed on the label. NFS was the quickest way onto the box at {m(nfs_in, 'gbps', 'GB/s')} but the slowest way off it at {m(nfs_out, 'gbps', 'GB/s')}.</p>
    {table(["Tool", "Direction", "GB/s", "Gbit/s"], rows, "data")}"""


def tiers():
    labels = ["Stripe (control)", "RAIDZ1", "RAIDZ2"]

    def pub(base, test, field):
        t = D.resolve(DATA, T(base, test))
        return T(base, test) + "." + field if t.get("publishable") else None

    panels = []
    for test, field, unit, title, condition in (
        (SEQR, "bw_gbps", "GB/s", "Sequential reads", "1M blocks"),
        (SEQW, "bw_gbps", "GB/s", "Sustained sequential writes", "1M blocks"),
        (R4R, "iops", "IOPS", "Random reads", "4K blocks"),
        (R4W, "iops", "IOPS", "Random writes", "4K blocks"),
    ):
        logarithmic = field == "iops"
        caption = f"{condition}, four jobs, five-drive ZFS layouts. Sorted by NVMe result."
        if logarithmic:
            caption += " Each gridline is ten times the last."
        panels.append(chart(f"c-tier-{test}", "scatter", title, labels,
                            [series("NVMe", [pub(n, test, field) for _, n, _ in TIER_PAIRS], NV),
                             series("Hard drives", [pub(h, test, field) for _, _, h in TIER_PAIRS], HD)],
                            unit, caption, better="higher", horizontal=True, log=logarithmic))
    rows = []
    for lay, n, h in TIER_PAIRS:
        for tier, base in (("NVMe", n), ("HDD", h)):
            rows.append([labels[["stripe", "raidz1", "raidz2"].index(lay)], tier,
                         m(base + ".usable_tib", "tib"),
                         st(T(base, SEQR1), "bw_gbps", "gbps", claim=False), st(T(base, SEQR), "bw_gbps", "gbps", claim=False),
                         st(T(base, SEQW), "bw_gbps", "gbps", claim=False), st(T(base, R4R), "iops", "iops", claim=False),
                         st(T(base, R4W), "iops", "iops", claim=False), st(T(base, MIX), "iops", "iops", claim=False)])
    n2 = ZM("stage2-raidz2-full")
    hdd_sync = T("hdd_wcache_off[layout_full=hdd-raidz2-wcache-off]", SYNC)
    return f"""
<section id="tiers" class="story">
  <div class="wrap">
    <p class="kicker">NVMe and hard drives</p>
    <h2>The same tests on both tiers</h2>
    <p class="who">The five NVMe drives and the five hard drives ran the same suite on the same ZFS layouts.</p>
    <div class="rec">
      <p class="rec-h">Recommended</p>
      <p class="rec-pick">ZFS RAIDZ2 across the five 28&nbsp;TB drives as a second pool for bulk data and backups, with ZFS metadata caching on</p>
      <ul>
        <li>{m(HZ2 + '.usable_tib', 'tib', 'TiB')} usable, {st(T(HZ2, SEQR1), 'bw_gbps', 'gbps', 'GB/s')} single-stream reads and {st(T(HZ2, SEQW), 'bw_gbps', 'gbps', 'GB/s')} sustained writes.</li>
        <li>Keep VMs, databases and search indexes on NVMe.</li>
      </ul>
    </div>
    {reading(f"Look at how far apart the two marks sit in each chart. On RAIDZ2, NVMe reads large files {dv('ratio', [T(n2, SEQR) + '.bw_gbps', T(HZ2, SEQR) + '.bw_gbps'], '×')} as fast, "
             f"but small random reads {dv('ratio', [T(n2, R4R) + '.iops', T(HZ2, R4R) + '.iops'], '×')} as fast. That second gap is the one you feel when opening folders, starting VMs or searching. "
             f"Sustained writes are much closer, at {dv('ratio', [T(n2, SEQW) + '.bw_gbps', T(HZ2, SEQW) + '.bw_gbps'], '×')}. The stripe has no redundancy and is there only to show the ceiling.")}
    <div class="chart-station grid2">{"".join(panels)}</div>
    <h3>Full results, metadata caching on</h3>
    {table(["Layout", "Tier", "TiB", "Seq read ×1 (GB/s)", "Seq read ×4 (GB/s)", "Seq write ×4 (GB/s)", "4K read (IOPS)", "4K write (IOPS)", "Mixed 70/30 (IOPS)"], rows, "data dense", caption="Storage tiers with metadata caching")}
    <h3>Hard-drive operations</h3>
    {table(["Measured on the five hard drives", "Result"], hdd_ops_rows(), "data")}
    <p class="note">Scrub and resilver ran with {m('hdd_extra.allocated_tb', 'plain', 'TB')} on the pool. Both take longer as it fills.</p>
    <ul class="take">
      <li><b>Hard drives read best with one stream.</b> On RAIDZ1, one reader got {st(T(HZ1, SEQR1), 'bw_gbps', 'gbps', 'GB/s')} and four got {st(T(HZ1, SEQR), 'bw_gbps', 'gbps', 'GB/s')} between them, because the heads have to seek between streams.</li>
      <li><b>Parity slows random reads on hard drives.</b> RAIDZ1 does {st(T(HZ1, R4R), 'iops', 'iops', 'IOPS')} against {st(T(HST, R4R), 'iops', 'iops', 'IOPS')} on the stripe, since one small read has to touch several drives.</li>
      <li><b>Sync writes are the exception.</b> With caches off, hard-drive RAIDZ2 did {st(hdd_sync, 'iops', 'iops', 'IOPS')} of 16K sync writes and NVMe RAIDZ2 did {st(T(RZ2, SYNC), 'iops', 'iops', 'IOPS')}. VMs still belong on NVMe because they also depend on random reads.</li>
    </ul>
  </div>
</section>"""


def story_ai():
    models = [("20b", "GPT-OSS 20B", "gpt-oss-20b-mxfp4"),
              ("120b", "GPT-OSS 120B", "gpt-oss-120b-mxfp4"),
              ("mg15", "Muse Glimmer 1.5 30B", "muse-glimmer-1.5-30b"),
              ("q122", "Qwen3.5-122B-A10B", "qwen3.5-122b-a10b-q4km")]
    c1 = chart("c-ai-decode", "bar", "Decode speed by model",
               [label for _, label, _ in models],
               [series("Vulkan", [inference_path(key, "tg128") for key, _, _ in models], VK_C)],
               "tok/s", "llama-bench tg128 on Vulkan with nothing in the context yet.", better="higher",
               horizontal=True, direct_values=True, label_heading="Model")
    depths = (0, 4096, 16384, 32768)
    c2 = chart("c-ai-depth", "line", "Decode speed as the context fills",
               ["0", "4k", "16k", "32k"],
               [series(label, [inference_path(key, "tg128", depth) for depth in depths], MODEL_C[color])
                for key, label, color in models],
               "tok/s", "llama-bench tg128 on Vulkan. Cached tokens are how much conversation or document the model is already holding.", better="higher",
               x_values=depths, label_heading="Cached tokens")
    pool_rows = []
    for pool, label in (("btrfs", "btrfs RAID5"), ("zfs", "ZFS RAIDZ1")):
        p = AI("gemma-4-26b-a4b-q4km", "HIP", pool)
        pool_rows.append([label, m(p + ".load.model_load_s", "s", "s"), m(p + ".tg128_card", "toks", "tok/s")])
    return f"""
<section id="ai-box" class="story">
  <div class="wrap">
    <p class="kicker">Use case 1</p>
    <h2>Local AI and RAG box</h2>
    <div class="rec">
      <p class="rec-h">Recommended</p>
      <p class="rec-pick">ZFS RAIDZ1 across all five NVMe · models resident in memory · Vulkan for inference</p>
      <ul>
        <li>{m(RZ1 + '.usable_tib', 'tib', 'TiB')} usable and {st(T(RZ1, SEQR), 'bw_gbps', 'gbps', 'GB/s')} cold sequential reads for model files and documents.</li>
        <li>Retained {m(DG('zfs-raidz1') + '.ratios.' + SEQR + '.degraded_pct_of_healthy', 'pct', '%')} of healthy sequential read throughput with one drive offline.</li>
        <li>GPT-OSS 120B runs at {m(inference_path('120b', 'tg128'), 'toks', 'tok/s')}, or {m(inference_path('120b', 'tg128', 32768), 'toks', 'tok/s')} with a 32k-token context.</li>
      </ul>
    </div>
    {reading(f"Decode speed is how fast the answer appears. People read at roughly five or six tokens a second, so every model here writes faster than you can read, and the extra speed matters most for code, long answers and agents. "
             f"Size alone does not predict it: GPT-OSS 120B decodes {dv('ratio', [inference_path('120b', 'tg128'), inference_path('mg15', 'tg128')], '×')} as fast as the 30B Glimmer, because it uses only part of its weights for each token. "
             f"Speeds fall as the context fills. At 32k tokens, GPT-OSS 120B keeps {dv('pct_of', [inference_path('120b', 'tg128', 32768), inference_path('120b', 'tg128')], '%')} of its starting speed.")}
    <div class="chart-station grid2">
      {c1}
      {c2}
    </div>
    {inference_retake("Inference results by context length", "data", "data stack")}
    {matched_models("Glimmer 30B against Qwen 27B", "data stack")}
    {dflash_server("Glimmer with speculative decoding", "data", "data stack")}
    <h3>Does the storage pool matter?</h3>
    <p>Only while the model loads. Gemma 4 26B loaded faster from btrfs, then ran at the same speed from either pool. Lower load times and higher decode rates are better.</p>
    {table(["Loaded from", "Cold load", "Decode tg128"], pool_rows, caption="Gemma 4 26B by storage pool")}
  </div>
</section>"""


def story_vm():
    zl = [("raid10", R10), ("raid10+spare", R10S), ("raidz1", RZ1), ("raidz2", RZ2)]

    def pub(base, test, field):
        t = D.resolve(DATA, T(base, test))
        return T(base, test) + "." + field if t.get("publishable") else None

    panels = []
    for test, title in ((SYNC, "16K sync writes"), (R4W, "4K random writes"), (MIX, "16K mixed I/O")):
        shown = [(k, b) for k, b in zl if pub(b, test, "iops")]
        caption = "ZFS zvols, caches off."
        if len(shown) < len(zl):
            caption += " RAIDZ1 is left out because its repeat runs disagreed."
        panels.append(chart(f"c-vm-{test}", "scatter", title, [LAYOUT_NAMES[k] for k, _ in shown],
                            [series("Result", [pub(b, test, "iops") for _, b in shown], C1)],
                            "IOPS", caption, better="higher", horizontal=True))
    rows = []
    for k, b in sorted(zl, key=lambda kb: -D.resolve(DATA, T(kb[1], SYNC) + ".iops")):
        rows.append([LAYOUT_NAMES[k], m(b + ".usable_tib", "tib"), st(T(b, SYNC), "iops", "iops", claim=False),
                     st(T(b, R4W), "iops", "iops", claim=False), st(T(b, R16W), "iops", "iops", claim=False),
                     st(T(b, MIX), "iops", "iops", claim=False)])
    rz1m, r10m = ZM("stage2-raidz1-full"), ZM("stage1-raid10-full")
    return f"""
<section id="vm-server" class="story alt">
  <div class="wrap">
    <p class="kicker">Use case 2</p>
    <h2>AI + VM server (Proxmox)</h2>
    <div class="rec">
      <p class="rec-h">Recommended</p>
      <p class="rec-pick">ZFS RAID10 on the four Gen4 ×1 drives for VM disks (zvols) · keep <span class="mono">sync</span> enabled</p>
      <ul>
        <li>Sync 16K writes, which databases and VM guests depend on, run at {st(T(R10, SYNC), 'iops', 'iops', 'IOPS')} on RAID10 against {st(T(RZ1, SYNC), 'iops', 'iops', 'IOPS')} on RAIDZ1.</li>
        <li>Mixed 70/30 IO reaches {st(T(R10, MIX), 'iops', 'iops', 'IOPS')}. The cost is capacity: {m(R10 + '.usable_tib', 'tib', 'TiB')} usable.</li>
        <li>If capacity matters more than sync speed, one RAIDZ1 pool with VM zvols also works ({m(RZ1 + '.usable_tib', 'tib', 'TiB')}).</li>
      </ul>
    </div>
    {reading(f"IOPS counts small operations finished per second. Sync writes matter most here, because a database or VM waits for each one to reach the drives before it carries on. "
             f"RAID10 finishes {dv('ratio', [T(R10, SYNC) + '.iops', T(RZ1, SYNC) + '.iops'], '×')} as many as RAIDZ1, which you would notice with several busy guests. "
             "For a few light VMs, RAIDZ1 is enough and gives you twice the space. Treat small differences as a tie.")}
    <div class="chart-station grid3">{"".join(panels)}</div>
    {table(["Layout", "TiB", "Sync 16K (IOPS)", "Rand write 4K (IOPS)", "Rand write 16K (IOPS)", "Mixed 70/30 (IOPS)"], rows)}
    <ul class="take">
      <li><b>The ×1 slots barely slow sync writes.</b> One drive at ×4 does them {dv('ratio', [T(X4, SYNC) + '.iops', T(X1, SYNC) + '.iops'], '×')} as fast as at ×1, against {dv('ratio', [T(X4, R16W) + '.iops', T(X1, R16W) + '.iops'], '×')} for 16K random writes and {dv('ratio', [T(X4, SEQR) + '.bw_gbps', T(X1, SEQR) + '.bw_gbps'], '×')} for sequential reads.</li>
      <li><b>ARC metadata caching helps reads, not sync.</b> With <span class="mono">primarycache=metadata</span>, 4K random reads on RAID10 rise to {st(T(r10m, R4R), 'iops', 'iops', 'IOPS')}, but RAIDZ1 sync writes fall to {st(T(rz1m, SYNC), 'iops', 'iops', 'IOPS')}.</li>
      <li><b>Never set <span class="mono">sync=disabled</span> on VM storage.</b> The NM790 has no power-loss protection, so a power cut could lose writes the guest believes are safe.</li>
      <li><b>Use the hard drives for VM backups, not VM disks.</b> Hard-drive RAIDZ1 does {st(T(HZ1, R4W), 'iops', 'iops', 'IOPS')} of 4K random writes against {st(T(ZM('stage2-raidz1-full'), R4W), 'iops', 'iops', 'IOPS')} on NVMe RAIDZ1.</li>
    </ul>
  </div>
</section>"""


def story_archive():
    arms = ["zfs-raidz1", "zfs-raidz2", "btrfs-raid10", "btrfs-raid5", "btrfs-raid6"]
    arm_label = {a["layout"]: a["arm"] for a in DATA["degraded_stage7"]}
    c = chart("c-degraded", "bar", "Read speed kept with one drive failed (% of healthy)",
              [arm_label[a] for a in arms],
              [series("Degraded seq read", [DG(a) + f".ratios.{SEQR}.degraded_pct_of_healthy" for a in arms], C1)],
              "%", "NVMe pools, half full, one drive removed. 100 would mean no slowdown.", better="higher",
              horizontal=True, max=100, direct_values=True)
    c2 = chart("c-rebuild", "scatter", "Time to rebuild onto a replacement drive",
               [arm_label[a] for a in arms],
               [series("Rebuild wall time", [DG(a) + ".rebuild_wall_s" for a in arms], C1)],
               "s", "NVMe pools, half full, no other load.", better="lower",
               horizontal=True, axis_minutes=True)
    rows = []
    for a, base in [("zfs-raidz1", RZ1), ("zfs-raidz2", RZ2), ("btrfs-raid10", BR10), ("btrfs-raid5", BR5), ("btrfs-raid6", BR6)]:
        g = DG(a)
        rows.append([arm_label[a], m(base + ".usable_tib", "tib"), st(T(base, SEQR), "bw_gbps", "gbps"),
                     m(DG(a) + '.ratios.' + SEQW + '.S1_healthy_gbps', 'gbps'), m(g + f".ratios.{SEQR}.degraded_pct_of_healthy", "pct", "%"),
                     m(g + ".rebuild_wall_s", "s", "s"), m(f"{T(base, SEQW)}.w_amp", "x", "×")])
    usb = "usb_sto13b"
    soak = "soak[layout=raidz1&test_id=SOAK-02_mixed_70r30w_16k_j4]"
    c1 = DATA["degraded_controls"]
    ctl1 = f"degraded_controls[replicate={c1[0]['replicate']}].ratios.{SEQW}.s4_over_s1_pct"
    return f"""
<section id="archive" class="story">
  <div class="wrap">
    <p class="kicker">Use case 3</p>
    <h2>Media and file archive</h2>
    <div class="rec">
      <p class="rec-h">Recommended</p>
      <p class="rec-pick">Bulk archive: ZFS RAIDZ2 on the five SATA hard drives · all-NVMe box: ZFS RAIDZ2 5-wide, or RAIDZ1 for the extra capacity · scrub monthly</p>
      <ul>
        <li>Hard-drive RAIDZ2: {m(HZ2 + '.usable_tib', 'tib', 'TiB')} and {st(T(HZ2, SEQR1), 'bw_gbps', 'gbps', 'GB/s')} single-stream reads, plenty for media and backups.</li>
        <li>NVMe RAIDZ2: {m(RZ2 + '.usable_tib', 'tib', 'TiB')}, {st(T(RZ2, SEQR), 'bw_gbps', 'gbps', 'GB/s')} cold reads, and {m(DG('zfs-raidz2') + '.ratios.' + SEQR + '.degraded_pct_of_healthy', 'pct', '%')} of read speed with a drive out.</li>
        <li>NVMe RAIDZ1: {m(RZ1 + '.usable_tib', 'tib', 'TiB')} and {m(DG('zfs-raidz1') + '.ratios.' + SEQR + '.degraded_pct_of_healthy', 'pct', '%')} degraded, rebuilt in {dv('minutes', [DG('zfs-raidz1') + '.rebuild_wall_s'], 'min')}.</li>
      </ul>
    </div>
    {reading("An archive is judged on its worst day. The first chart shows how much read speed is left while a drive is missing, and the second how long the pool stays exposed while it rebuilds. "
             "You want a long bar in the first and a dot far to the left in the second. The two ZFS layouts rebuild fastest. RAIDZ1 keeps more of its speed with a drive out, while RAIDZ2 can lose a second drive and still keep your data. "
             "btrfs RAID5 and RAID6 slow to a crawl until the rebuild finishes.")}
    <div class="chart-station grid2">
      {c}
      {c2}
    </div>
    {table(["Layout", "TiB", "Cold read (GB/s)", "Half-full write (GB/s)", "Read kept, drive out", "Rebuild", "Write amp"], rows)}
    <p class="note">Lower is better for rebuild time and write amplification, which is how many bytes reach the drives for each byte you save. Higher is better elsewhere.</p>
    <ul class="take">
      <li><b>Big writes slow down on these SSDs.</b> Repeating the same large write returned {m(ctl1, 'pct', '%')} of its first speed once the NM790’s cache was spent. Plan long ingests around the sustained rate.</li>
      <li><b>Heat was not a problem.</b> RAIDZ1 held {m(soak + '.bw_gbps', 'gbps', 'GB/s')} for an hour of mixed work, and the drives peaked at {m(soak + '.drive_temp_max_c', 'c', '°C')}.</li>
      <li><b>USB ingest.</b> A USB-attached NVMe drive copied into RAIDZ1 at {m(usb + '.read_mbps', 'mbps', 'MB/s')} and back out at {m(usb + '.write_mbps', 'mbps', 'MB/s')}.</li>
    </ul>
  </div>
</section>"""


def story_big():
    rows = []
    for model in ["deepseek-v31-ud-q2kxl", "kimi-k2-thinking-smol-iq1kt"]:
        for pool, lbl in [("btrfs", "btrfs RAID5"), ("zfs", "ZFS RAIDZ1")]:
            p = AI(model, "HIP", pool)
            rows.append([MODEL_NAMES[model], lbl, m(p + ".load.model_load_s", "s", "s"),
                         m(p + ".pp512_card", "toks"), m(p + ".tg128_card", "toks")])
    kb, kz = AI("kimi-k2-thinking-smol-iq1kt", "HIP", "btrfs"), AI("kimi-k2-thinking-smol-iq1kt", "HIP", "zfs")
    return f"""
<section id="big-models" class="story alt">
  <div class="wrap">
    <p class="kicker">Use case 4</p>
    <h2>Models larger than memory</h2>
    <div class="rec no">
      <p class="rec-h">No recommendation</p>
      <p class="rec-pick">Choose a model that fits in memory. Streaming one from storage is too slow to use interactively.</p>
      <ul>
        <li>Both models we streamed wrote fewer than two tokens a second.</li>
        <li>The pool changes the wait to load: Kimi K2 takes {m(kb + '.load.model_load_s', 's', 's')} from btrfs and {m(kz + '.load.model_load_s', 's', 's')} from ZFS.</li>
      </ul>
    </div>
    {reading("These models are bigger than the 128&nbsp;GB of memory, so parts of them are read from the drives for every token. "
             "Compare the decode column with your reading speed of roughly five or six tokens a second: a reply of a few hundred words takes minutes. A faster pool shortens the load but does not rescue the decode rate.")}
    {table(["Model", "Loaded from", "Cold load (lower is better)", "Prompt pp512 (tok/s)", "Decode tg128 (tok/s)"], rows)}
  </div>
</section>"""


def avoid():
    return f"""
<section id="avoid" class="band">
  <div class="wrap">
    <h2>Layouts to avoid, and why</h2>
    {reading("Each of these looks good on at least one headline number. The figure to weigh is the weakness, because that is what you meet when a drive fails or the workload changes.")}
    <div class="grid3">
      <article class="card warn"><h3>btrfs raid5/6 for primary data</h3>
        <p>It reads at {st(T(BR5, SEQR), 'bw_gbps', 'gbps', 'GB/s')} when healthy, but keeps only {m(DG('btrfs-raid5') + '.ratios.' + SEQR + '.degraded_pct_of_healthy', 'pct', '%')} of that with a drive out. RAID6 takes {dv('minutes', [DG('btrfs-raid6') + '.rebuild_wall_s'], 'min')} to rebuild. A power cut mid-write can also corrupt data, a known btrfs problem called the write hole.</p></article>
      <article class="card warn"><h3>mdadm raid5/6 for VMs or databases</h3>
        <p>RAID5 writes large files at {st(T(MD5, SEQW), 'bw_gbps', 'gbps', 'GB/s')}, but 16K random writes drop to {st(T(MD5, R16W), 'iops', 'iops', 'IOPS')} on RAID5 and {st(T(MD6, R16W), 'iops', 'iops', 'IOPS')} on RAID6. Use it for bulk sequential work only.</p></article>
      <article class="card warn"><h3>btrfs raid10 for single-stream reads</h3>
        <p>One reader gets {st(T(BR10, SEQR1), 'bw_gbps', 'gbps', 'GB/s')}, against {st(T(MD10, SEQR1), 'bw_gbps', 'gbps', 'GB/s')} from mdadm raid10 on the same drives.</p></article>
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
    ("cold", "Cold cache", [("zfs_stage12_cold", e) for e in DATA["zfs_stage12_cold"]] + [("fs_controls_cold", e) for e in DATA["fs_controls_cold"]]
     + [("hdd_cold", e) for e in DATA["hdd_cold"]]),
    ("metadata", "ZFS metadata ARC", [("zfs_stage12_metadata", e) for e in DATA["zfs_stage12_metadata"]] + [("hdd_metadata", e) for e in DATA["hdd_metadata"]]),
    ("warm", "Warm page cache (btrfs/mdadm)", [("fs_controls_warm", e) for e in DATA["fs_controls_warm"]]),
]


def test_path(sec, e, test):
    """Best sealed source for a cell. Hard-drive sync writes use the run with the drive write cache off."""
    if sec == "hdd_cold" and test == SYNC:
        return T(f"hdd_wcache_off[layout_full=hdd-{e['layout'].removeprefix('hdd-')}-wcache-off]", test)
    return T(f"{sec}[layout_full={e['layout_full']}]", test)


def explorer_data():
    out = {"axes": [{"key": k, "label": l, "unit": u} for k, l, _, _, u in AXES], "regimes": []}
    colours = {"raid10": "--raid10", "raid10+spare": "--raid10", "raidz1": "--raidz1", "raidz2": "--raidz2",
               "hdd-raidz1": "--raidz1", "hdd-raidz2": "--raidz2"}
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
                tp = test_path(sec, e, test)
                t = D.resolve(DATA, tp)
                path = f"{tp}.{field}"
                if t.get("publishable"):
                    vals[k] = D.resolve(DATA, path)
                    srcs[k] = path
                else:
                    vals[k] = None
                    srcs[k] = path
                    notes[k] = "non-steady" if t.get("steady") is False else "no figure"
            layout = e["layout"]
            family = layout.split("-")[0]
            colour = colours.get(layout, "--" + family if family in ("btrfs", "mdadm") else "--control")
            configs.append({"id": f"{rid}:{e['layout_full']}", "label": LAYOUT_NAMES.get(layout, layout),
                            "layout_full": e["layout_full"], "base": base, "color": colour,
                            "values": vals, "src": srcs, "notes": notes})
        out["regimes"].append({"id": rid, "label": rlabel, "configs": configs})
    return out


def explorer():
    return f"""
<section id="explore" class="band">
  <div class="wrap">
    <h2>Compare tested layouts</h2>
    {reading("Pick up to four layouts. Higher is better on every measure, the best of your picks is listed first, and a dot at the far right matches the best result we recorded. "
             "Compare ZFS with ZFS, and btrfs with mdadm, for random and sync I/O, because the two groups were tested through different interfaces. "
             "Warm results mostly show memory speed.")}
    <div class="ex" id="explorer">
      <fieldset class="ex-regime"><legend>Cache</legend><div id="ex-regimes"></div></fieldset>
      <fieldset class="ex-layouts"><legend>Layouts (max 4)</legend><div id="ex-configs"></div></fieldset>
      <p class="cap" id="ex-status" role="status"></p>
      <p class="cap" id="ex-cap">For sequential writes across ZFS and btrfs, use the half-full figures in <a href="#archive">Media and file archive</a>, where every pool started in the same state.</p>
      <div id="ex-chart" class="ex-chart" aria-labelledby="ex-cap"></div>
      <div id="ex-table"></div>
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
        for e in sorted(DATA[sec], key=lambda e: -e["tests"][SEQR]["bw_gbps"]):
            base = f"{sec}[layout_full={e['layout_full']}]"
            r = [LAYOUT_NAMES.get(e["layout"], e["layout"]), m(base + ".usable_tib", "tib")]
            for test, field, kind, _ in cols:
                tp = test_path(sec, e, test)
                if test not in e["tests"] or D.resolve(DATA, tp).get("unverified"):
                    r.append("—")
                else:
                    r.append(st(tp, field, kind, claim=False))
            rows.append(r)
        blocks.append(f"<h3>{esc(title)}</h3>" + table(["Layout", "TiB"] + [f"{c[3]}<br><small>{'GB/s' if c[2] == 'gbps' else 'IOPS'}</small>" for c in cols], rows, "data dense"))
    return f"""
<section id="data" class="band">
  <div class="wrap">
    <h2>All storage results</h2>
    {reading("This is the reference data behind the recommendations. Higher is better in every column, and each table is sorted by sequential read speed. "
             "Start with the cold tables, which show the drives themselves. The metadata and warm tables show how much caching adds on top.")}
    <details><summary>Show every published storage case (six tables)</summary>
    {''.join(blocks)}
    </details>
  </div>
</section>"""





def ext_src(sid):
    s = D.resolve(DATA, f"{EXT}.llm_sources.[id={sid}]")
    return f'<a href="{esc(s["url"])}" title="{esc(s["conditions"])}">{esc(s["name"])}</a>'


def inference_retake(heading, data_dir, table_class):
    models = {"20b": "GPT-OSS 20B MXFP4", "120b": "GPT-OSS 120B MXFP4",
              "q122": "Qwen3.5-122B-A10B Q4_K_M", "mg15": "Muse Glimmer 1.5 30B INT4-Q4_K"}
    chosen = []
    for model, label in models.items():
        for depth in (0, 4096, 16384, 32768):
            pp = m(inference_path(model, "pp512", depth), "toks")
            tg = m(inference_path(model, "tg128", depth), "toks")
            chosen.append([label, f"{depth:,}", pp, tg])
    return (
        f'<h3 id="inference-retake">{heading}</h3>\n'
        "<p>Higher is better in both columns. Prompt speed decides how long you wait before the first word, which matters when you "
        "paste in a long document. Decode speed decides how fast the answer then arrives.</p>\n"
        + table(["Model", "Cached tokens", "Prompt pp512 (tok/s)", "Decode tg128 (tok/s)"], chosen,
                table_class, caption="Inference results by context length")
        + '\n<p class="note">llama.cpp on Vulkan, full GPU offload, flash attention, f16 KV, batch 2,048, microbatch 512, eight threads, '
          f'models loaded with <code>-lm none</code>. <a href="{data_dir}/vulkan-retest.json">Samples and exact parameters</a>.</p>'
    )


def matched_models(heading, table_class):
    rows = []
    for depth in (0, 4096, 16384, 32768):
        row = [f"{depth:,}"]
        for model in ("q27", "mg15"):
            path = f"vulkan_retest.inference_retake.matched_models.results.[model={model}&depth={depth}"
            row.extend([m(path + "&metric=pp512].tps", "toks"), m(path + "&metric=tg128].tps", "toks")])
        rows.append(row)

    return (
        f'<h3 id="matched-models">{heading}</h3>\n'
        "<p>These two are close in size, so they compete for the same job. Higher is better. They read a short prompt at about the same speed. "
        "Glimmer writes faster at every context length, and its lead grows as the context fills. "
        "The Qwen model is Qwen3.8-27B UD-Q4_K_XL.</p>\n"
        + table(["Cached tokens", "Qwen prompt (tok/s)", "Qwen decode (tok/s)",
                 "Glimmer prompt (tok/s)", "Glimmer decode (tok/s)"], rows, table_class,
                caption="Matched llama-bench comparison, pp512 and tg128")
    )


def dflash_server(heading, data_dir, table_class):
    path = "vulkan_retest.dflash.results.[draft_max=5"
    greedy = m(path + "&temperature=0.0].tps", "toks")
    sampled = m(path + "&temperature=0.7].tps", "toks")
    return (
        f'<h3 id="dflash-server">{heading}</h3>\n'
        "<p>Speculative decoding has a small draft model guess ahead while the main model checks the guesses. Higher is better. "
        "These are llama-server rates on six fixed prompts, a different test from the llama-bench rates above, so read them as the speed to expect "
        "from a server and not as an exact multiple. With DFlash on, the wording changed on all six prompts at temperature 0, so do not expect the same answers you would get without it.</p>\n"
        + table(["Configuration", "Temperature 0 (tok/s)", "Temperature 0.7 (tok/s)"],
                [["DFlash, 5 draft tokens", greedy, sampled]], table_class)
        + f'\n<p class="note">768 tokens per answer, 65,536-token context, q8_0 KV. <a href="{data_dir}/vulkan-retest.json">Per-request timing</a>.</p>'
    )


def competitive_tables(table_class):
    blocks = []
    for model, key in [("gpt-oss-20b-mxfp4", "20b"), ("gpt-oss-120b-mxfp4", "120b")]:
        decode = inference_path(key, "tg128")
        rows = [(D.resolve(DATA, decode),
                 ["<b>N5 MAX (this page)</b>", "Vulkan (RADV)", m(inference_path(key, "pp512"), "toks"), m(decode, "toks"), "Our result"])]
        for rec in DATA[EXT]["llm"]:
            if rec["model"] != model:
                continue
            path = f"{EXT}.llm.[id={rec['id']}]"
            rows.append((rec["tg128"], [esc(rec["label"]), esc(rec["backend"]), m(path + ".pp512", "toks"), m(path + ".tg128", "toks"),
                                        ext_src(rec["src"]) + ' <span class="tag">external</span>']))
        rows = [r for _, r in sorted(rows, key=lambda x: -x[0])]
        blocks.append(f"<h3>{MODEL_NAMES[model]}</h3>" +
                      table(["Machine", "Backend", "Prompt pp512 (tok/s)", "Decode tg128 (tok/s)", "Source"], rows, table_class))
    return "".join(blocks)


FW120 = f"{EXT}.llm.[id=kyuz0-oss120-radv]"


def competitive_reading():
    return reading(
        f"Both machines use the same Ryzen AI Max+ 395 chip, so this checks whether the N5 MAX holds it back. Higher is better, sorted by decode speed. On GPT-OSS 120B with Vulkan, "
        f"the N5 MAX decodes at {dv('pct_of', [inference_path('120b', 'tg128'), FW120 + '.tg128'], '%')} of the Framework Desktop’s speed and reads prompts at {dv('pct_of', [inference_path('120b', 'pp512'), FW120 + '.pp512'], '%')}. "
        "Rows marked external are other people’s published results with their own drivers and settings, so gaps this small are not a reason to pick one machine over the other. Choose on drive bays, ports and price.")


def competitive():
    return f"""
<section id="competitive" class="band alt">
  <div class="wrap">
    <h2>Competitive analysis</h2>
    {competitive_reading()}
    {competitive_tables("data comparison")}
  </div>
</section>"""


def conclusion_body(anchor):
    """Shared by the results page and the print report; ``anchor`` prefixes section links."""
    q = "20b", "120b", "q122", "mg15"
    d20, d120, d122, dmg = (inference_path(k, "tg128") for k in q)
    keep = DG("zfs-raidz1") + f".ratios.{SEQR}.degraded_pct_of_healthy"
    soak = "soak[layout=raidz1&test_id=SOAK-02_mixed_70r30w_16k_j4]"
    nfs = "net_files.transfers.[id=NET-08&role=n5-{}].gbytes_per_s"
    return f"""<p class="lede"><strong>A remarkably powerful system in a small, quiet footprint.</strong> We found the N5 MAX to be one box that can serve as both a capable NAS and a local-AI machine.</p>
    <p>With a generous storage allocation it goes well beyond a typical five-bay NAS: five M.2 slots sit beside the five 3.5″ bays, for ten drive bays in all, and we know of nothing this size that matches it. Its 128&nbsp;GB of unified memory makes it far more capable than other NAS appliances.</p>
    <p>Even with that much memory and storage capacity, it costs well under most 128&nbsp;GB systems of comparable capability, and about the same as other Strix Halo machines that have no drive bays. For anyone weighing a Strix Halo system for inference and a separate NAS for storage, combining the two is the obvious move. The memory given over to storage is more than repaid by local models that can search a very large body of your own data where it lives.</p>
    <p>Businesses and organizations increasingly need exactly this kind of local AI system, and the N5 MAX meets that need.</p>
    <p class="note">Price comparison: US prices seen in December 2026, drives not included. Prices are moving quickly.</p>
    <h3>What the results show</h3>
    <ul class="take">
      <li><b>Local AI that fits on a shelf.</b> GPT-OSS 120B writes at {m(d120, 'toks', 'tok/s')} and still manages {m(inference_path('120b', 'tg128', 32768), 'toks', 'tok/s')} with 32k tokens in context. Qwen3.5-122B runs at {m(d122, 'toks', 'tok/s')} and GPT-OSS 20B at {m(d20, 'toks', 'tok/s')}. All of them outpace reading speed. Glimmer 30B is slower at {m(dmg, 'toks', 'tok/s')}, so pick models by measured speed and not by size.</li>
      <li><b>A real NAS in the same box.</b> Five NVMe drives in RAIDZ1 give {m(RZ1 + '.usable_tib', 'tib', 'TiB')} that reads at {st(T(RZ1, SEQR), 'bw_gbps', 'gbps', 'GB/s')}. Five hard drives in RAIDZ2 add {m(HZ2 + '.usable_tib', 'tib', 'TiB')} beside it.</li>
      <li><b>It survives failures.</b> NVMe RAIDZ1 kept {m(keep, 'pct', '%')} of its read speed with a drive pulled and rebuilt in {dv('minutes', [DG('zfs-raidz1') + '.rebuild_wall_s'], 'min')} when half full. The hard-drive pool can lose two drives.</li>
      <li><b>It stays steady under load.</b> Over an hour of mixed reads and writes, the SSDs peaked at {m(soak + '.drive_temp_max_c', 'c', '°C')} and throughput held.</li>
    </ul>
    <h3>Where it holds you back</h3>
    <ul class="take">
      <li><b>Four of the five NVMe slots are narrow.</b> A drive in a ×1 slot reads at {st(T(X1, SEQR), 'bw_gbps', 'gbps', 'GB/s')}, against {st(T(X4, SEQR), 'bw_gbps', 'gbps', 'GB/s')} in the ×4 slot. Pooling the drives hides this for large files. Small random reads and sync writes barely notice.</li>
      <li><b>The network is slower than the pool.</b> One 10GbE port tops out at {m(NET + '.line_rate_gbps', 'gbps', 'GB/s')}. NFS copies reached {m(nfs.format('receives'), 'gbps', 'GB/s')} onto the box and {m(nfs.format('sends'), 'gbps', 'GB/s')} off it. The full speed of the SSDs is only available to work running on the N5 MAX itself.</li>
      <li><b>Memory is a hard ceiling.</b> Models too big for 128&nbsp;GB fell below two tokens a second. If you need them, you need a different machine.</li>
      <li><b>RAIDZ1 is weak at sync writes.</b> It managed {st(T(RZ1, SYNC), 'iops', 'iops', 'IOPS')}, against {st(T(R10, SYNC), 'iops', 'iops', 'IOPS')} on RAID10. Several busy databases or VMs need the second layout, which costs about half the capacity.</li>
    </ul>
    <h3>How we would set it up</h3>
    <ol>
      <li>Put all five SSDs in <b>ZFS RAIDZ1</b> for models, documents and everyday VMs. If VMs or databases are the main job, use <b>RAID10</b> on the four ×1 drives instead.</li>
      <li>Put the five hard drives in <b>ZFS RAIDZ2</b> for media and for backups of the SSD pool, with metadata caching on.</li>
      <li>Run models on <b>Vulkan</b>, and keep them small enough to stay in memory. GPT-OSS 120B is the fastest large model we tested, and GPT-OSS 20B the fastest overall.</li>
      <li>Skip btrfs RAID5 and RAID6. They look fast until a drive fails.</li>
    </ol>
    <h3>Who it suits</h3>
    <p>It suits anyone who wants private AI working on a large collection of their own files, or a home lab that mixes a few VMs with local models. If you only need file storage, a simpler NAS will do, because the processor and memory would sit idle.</p>
    <p><a href="{anchor}#optimal">Recommended build</a> · <a href="{anchor}#downloads">Report and data</a></p>"""


def conclusion():
    return f"""
<section id="conclusion" class="band">
  <div class="wrap">
    <h2>Conclusion</h2>
    {conclusion_body("")}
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
                    explorer(), storage_tables(), competitive(), conclusion(), downloads()])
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
  <link rel="stylesheet" href="{asset("css/theme.css")}" />
  <link rel="stylesheet" href="{asset("css/results.css")}" />
  <script src="{asset("js/theme.js")}"></script>
  <script src="{asset("js/vendor/chart.umd.min.js")}" defer></script>
  <script src="{asset("js/results-charts.js")}" defer></script>
  <script src="{asset("js/hits.js")}" defer></script>
</head>
<body>
  <nav class="nav" aria-label="Sections">
    <div class="wrap nav-in">
      <a class="brand" href="#top"><img class="logo logo-light" src="media/brand/reckless-systems-logo-colour.svg" alt="Reckless Systems" width="34" height="34"><img class="logo logo-dark" src="media/brand/reckless-systems-logo-white.svg" alt="Reckless Systems" width="34" height="34"><span>{TITLE}</span></a>
      <div class="links">
        <a href="#verdict">Use cases</a>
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
    <p>Generated {esc(DATA['page']['generated_utc'])} at Bitcoin block {m('page.block_height', 'id')}</p>
    <p>We log visits on our own server: time, IP address, browser, referring site and which shared link was used. No cookies.</p>
    <p>© 2026 Reckless Systems</p>
  </div></footer>
  <noscript><img src="https://stats.reckless.systems/hit.gif?page=/n5-max/" width="1" height="1" alt=""></noscript>
  <script type="application/json" id="n5-data">{blob}</script>
</body>
</html>
"""


def report_reading(block):
    """The same summary in the print report's callout style."""
    return block.replace('<div class="reading"><p class="reading-h">How to read this</p><p>', '<div class="callout"><b class="t">How to read this</b>').replace("</p></div>", "</div>")


def main():
    out = page()
    with open(REPORT, encoding="utf-8") as fh:
        report = fh.read()
    before, remainder = report.split("<!-- vulkan-retest:start -->", 1)
    _, after = remainder.split("<!-- vulkan-retest:end -->", 1)
    report_section = "\n".join([
        inference_retake("4.1 Inference results by context length", "../data", "cmp"),
        matched_models("4.2 Glimmer 30B against Qwen 27B", "cmp"),
        dflash_server("4.3 Glimmer with speculative decoding", "../data", "cmp"),
    ])
    report_out = f"{before}<!-- vulkan-retest:start -->\n{report_section}\n<!-- vulkan-retest:end -->{after}"
    before, remainder = report_out.split("<!-- ai-software:start -->", 1)
    _, after = remainder.split("<!-- ai-software:end -->", 1)
    software_section = ai_software("../data", "cmp")
    report_out = f"{before}<!-- ai-software:start -->\n{software_section}\n<!-- ai-software:end -->{after}"
    before, remainder = report_out.split("<!-- current-competitive:start -->", 1)
    _, after = remainder.split("<!-- current-competitive:end -->", 1)
    report_out = f"{before}<!-- current-competitive:start -->\n{report_reading(competitive_reading())}\n{competitive_tables('cmp')}\n<!-- current-competitive:end -->{after}"
    before, remainder = report_out.split("<!-- conclusion:start -->", 1)
    _, after = remainder.split("<!-- conclusion:end -->", 1)
    report_out = (f'{before}<!-- conclusion:start --><section id="conclusion"><h2>10 · Conclusion</h2>\n'
                  f'{conclusion_body("../")}\n</section><!-- conclusion:end -->{after}')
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
