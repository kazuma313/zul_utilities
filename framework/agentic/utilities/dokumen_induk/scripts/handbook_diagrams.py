"""Blok flow dan topology untuk dokumen induk.

flow menggambar komponen sebagai kotak di grid dan lalu lintas sebagai titik
yang bergerak di setiap panah. Jarak antartitik dan tebal garis mengikuti
angka rate yang diukur, jadi panah yang lebih ramai terlihat lebih padat. Daftar
bernomor di bawah gambar menyebut setiap panah beserta angkanya, dan nomor
yang sama tertulis di panahnya.

Gambar flow tampil dengan ukuran aslinya. Bila grid-nya lebih lebar daripada
tingginya, ada juga versi tegak (kolom dan baris ditukar) yang dipakai saat
layar terlalu sempit untuk versi lebar. Bila masih tidak muat, gambar bisa
digeser ke samping di dalam bingkainya.

topology mendaftar apa saja yang berjalan, per lapisan, dengan satu kotak
kecil untuk setiap salinan, misalnya satu pod.

Modul ini tidak mengimpor build_handbook. build_handbook mendaftarkan fungsi
check_*, render_*, dan *_text di sini sebagai jenis blok.
"""

from __future__ import annotations

import math
import re
from html import escape

NODE_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,29}")
CELL_W, CELL_H = 220, 140
BOX_W, BOX_H = 144, 62
GAP = 6
OFFSET = 9
LINE_CHARS, LINE_MAX, LINE_H = 17, 3, 16
BADGE_AT = 0.35
MAX_NODES = 12
MAX_GRID = 6
DOT_GAP = 18
MAX_RATE = 1e12
UNIT_CHARS = 20
EDGE_CHARS = 40
SHRINK = 0.86
SPEED = 40
MAX_TIERS = 8
MAX_ITEMS = 12
MAX_SQUARES = 12
MAX_COUNT = 9999


def _filled(value) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _list(value) -> list:
    return value if isinstance(value, list) else []


def _amount(value) -> str:
    if isinstance(value, int) or float(value).is_integer():
        return f"{int(value):,}"
    return f"{value:,.2f}".rstrip("0").rstrip(".")


def _whole(value, low: int, high: int) -> bool:
    return (
        isinstance(value, int) and not isinstance(value, bool) and low <= value <= high
    )


def _rate(value) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return 0 <= value <= MAX_RATE


def wrap(text: str) -> list[str]:
    """Nama komponen dalam baris paling panjang LINE_CHARS huruf, dipecah di spasi."""
    lines: list[str] = []
    for word in text.split():
        if lines and len(lines[-1]) + 1 + len(word) <= LINE_CHARS:
            lines[-1] += " " + word
        else:
            lines.append(word)
    return lines


# ---------------------------------------------------------------------------
# Alur
# ---------------------------------------------------------------------------


def check_flow(flow, where: str, ctx, errors, warnings) -> None:
    if not isinstance(flow, dict):
        errors.append(
            f'{where}: tulis {{"title": ..., "unit": ..., "source": ..., '
            '"nodes": [...], "edges": [...]}.'
        )
        return
    for key, hint in (
        ("title", "judul gambar"),
        ("unit", "satuan rate, misalnya 'per minute'"),
        ("source", "asal angka rate: alat ukur, instance, dan waktunya"),
    ):
        if not _filled(flow.get(key)):
            errors.append(f"{where}.{key}: tulis {hint}.")
    if _filled(flow.get("unit")) and len(flow["unit"]) > UNIT_CHARS:
        errors.append(f"{where}.unit: paling banyak {UNIT_CHARS} huruf.")
    ids = _check_nodes(flow.get("nodes"), where, errors)
    if ids:
        _check_edges(flow.get("edges"), where, ids, errors)


def _check_nodes(nodes, where: str, errors) -> set:
    if not isinstance(nodes, list) or not 2 <= len(nodes) <= MAX_NODES:
        errors.append(f"{where}.nodes: tulis 2 sampai {MAX_NODES} komponen.")
        return set()
    ids: set = set()
    cells: set = set()
    for index, node in enumerate(nodes):
        place = f"{where}.nodes[{index}]"
        if not isinstance(node, dict):
            errors.append(f"{place}: harus berupa objek.")
            continue
        node_id = node.get("id")
        if not (isinstance(node_id, str) and NODE_ID.fullmatch(node_id)):
            errors.append(f"{place}.id: pakai huruf kecil, angka, dan '-'.")
        elif node_id in ids:
            errors.append(f"{place}.id: '{node_id}' sudah dipakai.")
        else:
            ids.add(node_id)
        label = node.get("label")
        lines = wrap(label) if _filled(label) else []
        if not lines or len(lines) > LINE_MAX or max(map(len, lines)) > LINE_CHARS:
            errors.append(
                f"{place}.label: tulis nama komponen yang muat di {LINE_MAX} baris "
                f"berisi paling banyak {LINE_CHARS} huruf."
            )
        cell = (node.get("col"), node.get("row"))
        if not all(_whole(value, 0, MAX_GRID - 1) for value in cell):
            errors.append(
                f"{place}: col dan row adalah bilangan bulat 0 sampai {MAX_GRID - 1}."
            )
        elif cell in cells:
            errors.append(f"{place}: col {cell[0]} dan row {cell[1]} sudah dipakai.")
        else:
            cells.add(cell)
    return ids


def _check_edges(edges, where: str, ids: set, errors) -> None:
    if not isinstance(edges, list) or not edges:
        errors.append(f"{where}.edges: tulis minimal satu panah.")
        return
    pairs: set = set()
    for index, edge in enumerate(edges):
        place = f"{where}.edges[{index}]"
        if not isinstance(edge, dict):
            errors.append(f"{place}: harus berupa objek.")
            continue
        ends = (edge.get("from"), edge.get("to"))
        if not all(isinstance(end, str) and end in ids for end in ends):
            errors.append(f"{place}: from dan to harus id komponen di nodes.")
        elif ends[0] == ends[1]:
            errors.append(f"{place}: from dan to harus dua komponen yang berbeda.")
        elif ends in pairs:
            errors.append(f"{place}: panah dari {ends[0]} ke {ends[1]} sudah ada.")
        else:
            pairs.add(ends)
        if not _rate(edge.get("rate")):
            errors.append(
                f"{place}.rate: tulis angka yang diukur, 0 atau lebih, dalam satuan unit."
            )
        label = edge.get("label")
        if not _filled(label) or len(label) > EDGE_CHARS:
            errors.append(
                f"{place}.label: tulis apa yang lewat di panah ini, paling banyak "
                f"{EDGE_CHARS} huruf."
            )


def render_flow(flow: dict, ctx) -> str:
    fid = ctx.new_id("flow-")
    wide, width = _drawing(flow, fid, "wide", swap=False)
    tall = ""
    cols = 1 + max(node["col"] for node in flow["nodes"])
    rows = 1 + max(node["row"] for node in flow["nodes"])
    if rows < cols:
        tall, _ = _drawing(flow, fid, "tall", swap=True)
        ctx.styles.append(
            f"#{fid}{{container:{fid}/inline-size}}#{fid} .tall{{display:none}}"
            f"@container {fid} (max-width:{math.ceil(width * SHRINK) - 1}px){{"
            f"#{fid} .wide{{display:none}}#{fid} .tall{{display:block}}}}"
        )
    names = {node["id"]: node["label"] for node in flow["nodes"]}
    unit = escape(flow["unit"])
    arrows = "".join(
        f"<li><b>{escape(names[edge['from']])} → {escape(names[edge['to']])}</b>: "
        f"{escape(edge['label'])}, {_amount(edge['rate'])} {unit}.</li>"
        for edge in flow["edges"]
    )
    return (
        f'<figure class="flow" id="{fid}"><figcaption id="{fid}-title">'
        f'{escape(flow["title"])}</figcaption><div class="bar"><button type="button" '
        'class="play" hidden>Pause</button><span>The dots move along each arrow. More '
        "dots and a thicker line mean more traffic.</span></div>"
        f'<div class="wrap">{wide}{tall}</div><ol class="arrows">{arrows}</ol>'
        f'<p class="src">Numbers from {escape(flow["source"])}.</p></figure>'
    )


def _drawing(flow: dict, fid: str, name: str, swap: bool) -> tuple[str, int]:
    """Satu SVG flow. swap menukar kolom dan baris untuk versi tegak."""
    spot = {
        node["id"]: (node["row"], node["col"]) if swap else (node["col"], node["row"])
        for node in flow["nodes"]
    }
    width = CELL_W * (1 + max(x for x, _ in spot.values()))
    height = CELL_H * (1 + max(y for _, y in spot.values()))
    centre = {
        key: ((x + 0.5) * CELL_W, (y + 0.5) * CELL_H) for key, (x, y) in spot.items()
    }
    top = max(edge["rate"] for edge in flow["edges"])
    pairs = {(edge["from"], edge["to"]) for edge in flow["edges"]}
    arrow = f"{fid}-{name}-arrow"
    edges, badges = [], []
    for number, edge in enumerate(flow["edges"], 1):
        (x1, y1), (x2, y2) = centre[edge["from"]], centre[edge["to"]]
        if (edge["to"], edge["from"]) in pairs:
            length = math.hypot(x2 - x1, y2 - y1)
            dx, dy = (y1 - y2) / length * OFFSET, (x2 - x1) / length * OFFSET
            x1, y1, x2, y2 = x1 + dx, y1 + dy, x2 + dx, y2 + dy
        (x1, y1), (x2, y2) = _exit(x1, y1, x2, y2), _exit(x2, y2, x1, y1)
        edges.append(_edge(edge["rate"], top, (x1, y1, x2, y2), f"{arrow}-{number}"))
        bx, by = x1 + (x2 - x1) * BADGE_AT, y1 + (y2 - y1) * BADGE_AT
        badges.append(
            f'<g class="badge"><circle cx="{bx:.1f}" cy="{by:.1f}" r="12"/>'
            f'<text x="{bx:.1f}" y="{by:.1f}">{number}</text></g>'
        )
    boxes = "".join(_box(node, *centre[node["id"]]) for node in flow["nodes"])
    svg = (
        f'<svg class="{name}" viewBox="0 0 {width} {height}" width="{width}" '
        f'height="{height}" style="max-width:{width}px;min-width:'
        f'{math.ceil(width * SHRINK)}px" role="img" aria-labelledby="{fid}-title">'
        f'{"".join(edges)}{boxes}{"".join(badges)}</svg>'
    )
    return svg, width


def _exit(x1: float, y1: float, x2: float, y2: float) -> tuple[float, float]:
    """Titik di garis dari (x1, y1) ke (x2, y2), tepat di luar kotak di (x1, y1)."""
    dx, dy = x2 - x1, y2 - y1
    limits = [(BOX_W / 2 + GAP) / abs(dx)] if dx else []
    limits += [(BOX_H / 2 + GAP) / abs(dy)] if dy else []
    step = min(limits)
    return x1 + dx * step, y1 + dy * step


def _edge(rate, top, line: tuple, arrow: str) -> str:
    """Satu panah: garis, kepala panah yang besarnya ikut tebal garis, dan titik."""
    x1, y1, x2, y2 = line
    width = 1.5 + 4.5 * math.log1p(rate) / math.log1p(top) if top else 1.5
    length = math.hypot(x2 - x1, y2 - y1)
    head = 8 + 1.5 * width
    stop_x = x2 - (x2 - x1) / length * head
    stop_y = y2 - (y2 - y1) / length * head
    count = max(1, round(rate / top * length / DOT_GAP)) if rate else 0
    dots = "".join(
        f'<circle class="dot" r="3" cx="{x1 + (x2 - x1) * t:.1f}" '
        f'cy="{y1 + (y2 - y1) * t:.1f}"/>'
        for t in ((index + 0.5) / count for index in range(count))
    )
    return (
        f'<g class="edge" data-line="{x1:.1f} {y1:.1f} {x2:.1f} {y2:.1f}">'
        f'<marker id="{arrow}" viewBox="0 0 10 10" refX="0" refY="5" '
        f'markerWidth="{head:.1f}" markerHeight="{head:.1f}" '
        'markerUnits="userSpaceOnUse" orient="auto"><path d="M0 0L10 5L0 10z"/>'
        f'</marker><line x1="{x1:.1f}" y1="{y1:.1f}" x2="{stop_x:.1f}" '
        f'y2="{stop_y:.1f}" stroke-width="{width:.1f}" marker-end="url(#{arrow})"/>'
        f"{dots}</g>"
    )


def _box(node: dict, cx: float, cy: float) -> str:
    lines = wrap(node["label"])
    first = cy - (len(lines) - 1) * LINE_H / 2
    spans = "".join(
        f'<tspan x="{cx:.1f}" y="{first + index * LINE_H:.1f}">{escape(line)}</tspan>'
        for index, line in enumerate(lines)
    )
    return (
        f'<g class="node"><rect x="{cx - BOX_W / 2:.1f}" y="{cy - BOX_H / 2:.1f}" '
        f'width="{BOX_W}" height="{BOX_H}" rx="8"/><text>{spans}</text></g>'
    )


def flow_text(flow) -> list:
    if not isinstance(flow, dict):
        return []
    parts = [flow.get("title"), flow.get("source")]
    for key in ("nodes", "edges"):
        parts += [
            item.get("label") for item in _list(flow.get(key)) if isinstance(item, dict)
        ]
    return [part for part in parts if isinstance(part, str)]


FLOW_SCRIPT = (
    "(()=>{const still=matchMedia('(prefers-reduced-motion: reduce)').matches;"
    "for(const box of document.querySelectorAll('.flow')){"
    "const edges=[...box.querySelectorAll('.edge')].map(g=>{"
    "const [x1,y1,x2,y2]=g.dataset.line.split(' ').map(Number);"
    "return{x1,y1,dx:x2-x1,dy:y2-y1,length:Math.hypot(x2-x1,y2-y1)||1,"
    "dots:[...g.querySelectorAll('.dot')]}});"
    "const button=box.querySelector('.play');let playing=false,clock=0,last=0;"
    "const draw=()=>{for(const e of edges){e.dots.forEach((dot,i)=>{"
    f"const t=((i+0.5)/e.dots.length+clock*{SPEED}/e.length)%1;"
    "dot.setAttribute('cx',(e.x1+e.dx*t).toFixed(1));"
    "dot.setAttribute('cy',(e.y1+e.dy*t).toFixed(1))})}};"
    "const frame=now=>{if(!playing)return;"
    "clock+=last?Math.min(now-last,100)/1000:0;last=now;draw();"
    "requestAnimationFrame(frame)};"
    "const set=on=>{playing=on;last=0;button.textContent=on?'Pause':'Play';"
    "if(on)requestAnimationFrame(frame)};"
    "button.hidden=false;button.addEventListener('click',()=>set(!playing));"
    "set(!still)}})();"
)


# ---------------------------------------------------------------------------
# Topologi
# ---------------------------------------------------------------------------


def check_topology(topology, where: str, ctx, errors, warnings) -> None:
    if not isinstance(topology, dict):
        errors.append(
            f'{where}: tulis {{"title": ..., "source": ..., "tiers": [...]}}.'
        )
        return
    if not _filled(topology.get("title")):
        errors.append(f"{where}.title: tulis judul gambar.")
    source = topology.get("source")
    if source is None:
        warnings.append(
            f"{where}.source: tulis asal daftar ini, misalnya file deploy dan commit-nya."
        )
    elif not _filled(source):
        errors.append(f"{where}.source: harus berupa teks.")
    tiers = topology.get("tiers")
    if not isinstance(tiers, list) or not 1 <= len(tiers) <= MAX_TIERS:
        errors.append(f"{where}.tiers: tulis 1 sampai {MAX_TIERS} lapisan.")
        return
    for index, tier in enumerate(tiers):
        place = f"{where}.tiers[{index}]"
        if not isinstance(tier, dict) or not _filled(tier.get("name")):
            errors.append(f"{place}.name: tulis nama lapisan.")
            continue
        items = tier.get("items")
        if not isinstance(items, list) or not 1 <= len(items) <= MAX_ITEMS:
            errors.append(f"{place}.items: tulis 1 sampai {MAX_ITEMS} komponen.")
            continue
        for number, item in enumerate(items):
            spot = f"{place}.items[{number}]"
            if not isinstance(item, dict) or not _filled(item.get("label")):
                errors.append(f"{spot}.label: tulis nama komponen.")
                continue
            if not _whole(item.get("count"), 1, MAX_COUNT):
                errors.append(
                    f"{spot}.count: tulis jumlah salinan yang berjalan, 1 sampai "
                    f"{MAX_COUNT}."
                )
            if "note" in item and not _filled(item["note"]):
                errors.append(f"{spot}.note: harus berupa teks.")


def render_topology(topology: dict, ctx) -> str:
    tiers = "".join(
        f'<li class="tier"><p class="name">{escape(tier["name"])}</p><ul>'
        + "".join(_unit(item) for item in tier["items"])
        + "</ul></li>"
        for tier in topology["tiers"]
    )
    source = (
        f'<p class="src">Source: {escape(topology["source"])}.</p>'
        if topology.get("source")
        else ""
    )
    return (
        f'<figure class="topo"><figcaption>{escape(topology["title"])}</figcaption>'
        f'<ol class="tiers">{tiers}</ol>{source}</figure>'
    )


def _unit(item: dict) -> str:
    count = item["count"]
    squares = '<span class="sq"></span>' * min(count, MAX_SQUARES)
    more = (
        f'<span class="more">+{count - MAX_SQUARES}</span>'
        if count > MAX_SQUARES
        else ""
    )
    note = (
        f'<span class="what">{escape(item["note"])}</span>' if item.get("note") else ""
    )
    return (
        f'<li><span class="sqs" aria-hidden="true">{squares}{more}</span>'
        f'<b>{_amount(count)} × {escape(item["label"])}</b>{note}</li>'
    )


def topology_text(topology) -> list:
    if not isinstance(topology, dict):
        return []
    parts = [topology.get("title"), topology.get("source")]
    for tier in _list(topology.get("tiers")):
        if not isinstance(tier, dict):
            continue
        parts.append(tier.get("name"))
        for item in _list(tier.get("items")):
            if isinstance(item, dict):
                parts += [item.get("label"), item.get("note")]
    return [part for part in parts if isinstance(part, str)]


STYLE = (
    ".flow{margin:18px 0}.flow figcaption,.topo figcaption{font-weight:600}"
    ".flow .bar{display:flex;flex-wrap:wrap;align-items:center;gap:6px 12px;"
    "margin:6px 0;font-size:14px;color:var(--text-2)}"
    ".flow .play{font:inherit;font-size:14px;padding:3px 14px;border:1px solid "
    "var(--border);border-radius:15px;background:var(--surface);color:var(--text-1);"
    "cursor:pointer}.flow .play:focus-visible{outline:2px solid var(--accent)}"
    ".flow svg{display:block;width:100%;height:auto}"
    ".flow rect{fill:var(--panel);stroke:var(--border);stroke-width:1.5}"
    ".flow .node text{fill:var(--text-1);font-size:14px;text-anchor:middle;"
    "dominant-baseline:central}"
    ".flow line{stroke:var(--edge)}.flow marker path{fill:var(--edge)}"
    ".flow .dot{fill:var(--accent)}"
    ".flow .badge circle{fill:var(--surface);stroke:var(--edge);stroke-width:1.5}"
    ".flow .badge text{fill:var(--text-1);font-size:14px;font-weight:650;"
    "text-anchor:middle;dominant-baseline:central}"
    ".flow .arrows{margin:8px 0 4px;padding-left:24px}@media print{.flow .bar{display:none}}"
    ".topo{margin:18px 0}.topo .tiers{list-style:none;padding:0;margin:8px 0}"
    ".topo .tier{border-left:3px solid var(--border);padding:2px 0 2px 12px;"
    "margin:0 0 12px}.topo .name{margin:0 0 6px;font-weight:600}"
    ".topo .tier ul{list-style:none;padding:0;margin:0;display:flex;flex-wrap:wrap;"
    "gap:8px}.topo .tier li{border:1px solid var(--border);border-radius:8px;"
    "padding:6px 10px;background:var(--panel);font-size:14px;max-width:100%}"
    ".topo .sqs{display:flex;flex-wrap:wrap;align-items:center;gap:3px;"
    "margin-bottom:4px}.topo .sq{width:10px;height:10px;border-radius:2px;"
    "background:var(--accent)}.topo .more{font-size:13px;color:var(--text-2);"
    "margin-left:3px}.topo .what{display:block;font-size:13px;color:var(--text-2)}"
)
