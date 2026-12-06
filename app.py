import html
from typing import Dict, List, Optional, Tuple

import streamlit as st

PAGE_BITS = 8
PAGE_COUNT = 2 ** PAGE_BITS
LEVEL_BITS = 4
LEVEL_SIZE = 2 ** LEVEL_BITS
FRAME_COUNT = 16
BUCKET_COUNT = 5
HASH_MULTIPLIER = 3

PROCESS_MAPS: Dict[int, Dict[int, int]] = {
    101: {3: 5, 4: 9, 5: 2, 65: 12, 66: 7, 200: 14, 201: 1, 202: 11, 203: 4},
    202: {2: 3, 6: 8, 7: 6, 80: 13, 81: 10, 240: 0, 241: 15},
}


def hash_index(pid: int, vpn: int) -> int:
    return (pid * HASH_MULTIPLIER + vpn) % BUCKET_COUNT


def build_hash_table() -> List[List[dict]]:
    buckets: List[List[dict]] = [[] for _ in range(BUCKET_COUNT)]
    for pid, mappings in PROCESS_MAPS.items():
        for vpn, pfn in sorted(mappings.items()):
            buckets[hash_index(pid, vpn)].append({"pid": pid, "vpn": vpn, "pfn": pfn})
    return buckets


def lookup_single(pid: int, vpn: int) -> Tuple[bool, Optional[int]]:
    pfn = PROCESS_MAPS[pid].get(vpn)
    return pfn is not None, pfn


def lookup_multilevel(pid: int, vpn: int) -> Tuple[bool, Optional[int], int, int, List[int]]:
    l1 = (vpn >> LEVEL_BITS) & 0x0F
    l2 = vpn & 0x0F
    allocated = sorted({page >> LEVEL_BITS for page in PROCESS_MAPS[pid]})
    pfn = PROCESS_MAPS[pid].get(vpn)
    return pfn is not None, pfn, l1, l2, allocated


def lookup_hashed(pid: int, vpn: int, buckets=None):
    buckets = buckets if buckets is not None else build_hash_table()
    bucket = hash_index(pid, vpn)
    visited = []
    for node in buckets[bucket]:
        visited.append(node)
        if node["pid"] == pid and node["vpn"] == vpn:
            return True, node["pfn"], bucket, visited
    return False, None, bucket, visited


def build_inverted_table() -> List[dict]:
    by_frame = {frame: {"frame": frame, "pid": None, "vpn": None} for frame in range(FRAME_COUNT)}
    for pid, mappings in PROCESS_MAPS.items():
        for vpn, frame in mappings.items():
            if by_frame[frame]["pid"] is not None:
                raise ValueError(f"Physical frame {frame} is assigned more than once.")
            by_frame[frame] = {"frame": frame, "pid": pid, "vpn": vpn}
    return [by_frame[frame] for frame in range(FRAME_COUNT)]


def lookup_inverted(pid: int, vpn: int, rows=None):
    rows = rows if rows is not None else build_inverted_table()
    for examined, row in enumerate(rows, 1):
        if row["pid"] == pid and row["vpn"] == vpn:
            return True, row["frame"], examined
    return False, None, len(rows)


def all_lookup_results(pid: int, vpn: int) -> Dict[str, Optional[int]]:
    buckets = build_hash_table()
    inverted = build_inverted_table()
    s_ok, s_pfn = lookup_single(pid, vpn)
    m_ok, m_pfn, *_ = lookup_multilevel(pid, vpn)
    h_ok, h_pfn, *_ = lookup_hashed(pid, vpn, buckets)
    i_ok, i_pfn, *_ = lookup_inverted(pid, vpn, inverted)
    return {
        "Single-Level": s_pfn if s_ok else None,
        "Multilevel": m_pfn if m_ok else None,
        "Hashed": h_pfn if h_ok else None,
        "Inverted": i_pfn if i_ok else None,
    }


def esc(value) -> str:
    return html.escape(str(value))


def state_class(selected=False, valid=True, mapped=False) -> str:
    if selected:
        return "selected valid" if valid else "selected invalid"
    if mapped:
        return "mapped"
    return "invalid" if not valid else ""


def arrow(label: str = "") -> str:
    return f'<div class="arrow-wrap"><div class="arrow-line"></div><div class="arrow-head">▶</div><div class="arrow-label">{esc(label)}</div></div>'


def vertical_arrow(label: str = "") -> str:
    return f'<div class="v-arrow"><span>↓</span><small>{esc(label)}</small></div>'


def physical_rows(selected_pfn: Optional[int]) -> str:
    occupants = {row["frame"]: row for row in build_inverted_table()}
    rows = []
    for frame in range(FRAME_COUNT):
        row = occupants[frame]
        selected = selected_pfn == frame
        cls = "selected valid" if selected else ("mapped" if row["pid"] is not None else "invalid")
        detail = f'PID {row["pid"]} · VPN {row["vpn"]}' if row["pid"] is not None else "Free frame"
        rows.append(f'<div class="mem-row {cls}"><span class="idx">{frame}</span><span><b>Frame {frame}</b><small>{esc(detail)}</small></span></div>')
    return "".join(rows)


def single_level_html(pid: int, vpn: int) -> str:
    mapping = PROCESS_MAPS[pid]
    pfn = mapping.get(vpn)
    start = (vpn // 16) * 16
    pages, entries = [], []
    for page in range(start, start + 16):
        mapped = page in mapping
        selected = page == vpn
        pages.append(
            f'<div class="mem-row {state_class(selected, mapped, mapped)}"><span class="idx">{page}</span>'
            f'<span><b>Page {page}</b><small>{"Mapped" if mapped else "Not mapped"}</small></span></div>'
        )
        entries.append(
            f'<div class="table-row {state_class(selected, mapped, mapped)}"><span>VPN {page}</span>'
            f'<span class="pfn">{f"PFN {mapping[page]}" if mapped else "Invalid"}</span></div>'
        )
    result_label = f"PFN {pfn}" if pfn is not None else "Not Present"
    status = f"Page {vpn} maps to Frame {pfn}" if pfn is not None else f"Page {vpn} is not present"
    return f'''
    <div class="single-path-title"><b>Translation path:</b> PID {pid} · Virtual Page {vpn} → Page-Table Entry {vpn} → {result_label}</div>
    <div class="diagram three-col reference-layout">
      <section class="memory-column"><div class="panel-title">VIRTUAL MEMORY</div><div class="panel-sub">Selected 16-page region · {start}–{start+15}</div><div class="memory-stack">{''.join(pages)}</div><div class="under-label">256 virtual pages total</div></section>
      {arrow(f'VPN {vpn}')}
      <section class="memory-column page-table-column"><div class="panel-title">SINGLE-LEVEL PAGE TABLE</div><div class="panel-sub">Entry {vpn} is indexed directly by the VPN</div><div class="table-head"><span>VPN</span><span>PFN / Status</span></div><div class="memory-stack">{''.join(entries)}</div><div class="under-label">Full table: 256 possible entries</div></section>
      {arrow(result_label)}
      <section class="memory-column"><div class="panel-title">PHYSICAL MEMORY</div><div class="panel-sub">16 frames · {esc(status)}</div><div class="memory-stack">{physical_rows(pfn)}</div><div class="under-label">One highlighted frame when mapping is valid</div></section>
    </div>'''


def multilevel_html(pid: int, vpn: int) -> str:
    valid, pfn, l1, l2, allocated = lookup_multilevel(pid, vpn)
    table_exists = l1 in allocated
    l1_rows = []
    for idx in range(16):
        exists = idx in allocated
        selected = idx == l1
        label = f"L2 Table {idx}" if exists else "Not allocated"
        l1_rows.append(
            f'<div class="table-row {state_class(selected, exists, exists)}"><span>L1 {idx:02d}</span><span>{label}</span></div>'
        )

    l2_rows = []
    for idx in range(16):
        page = (l1 << 4) | idx
        mapped = table_exists and page in PROCESS_MAPS[pid]
        selected = idx == l2
        label = f"PFN {PROCESS_MAPS[pid][page]}" if mapped else ("Invalid" if table_exists else "—")
        l2_rows.append(
            f'<div class="table-row {state_class(selected, mapped, table_exists)}"><span>L2 {idx:02d} · VPN {page}</span><span>{label}</span></div>'
        )

    result = f"PFN {pfn}" if valid else "Page Not Present"
    l2_title = f"LEVEL-2 TABLE {l1}" if table_exists else f"LEVEL-2 TABLE {l1} · NOT ALLOCATED"
    l2_sub = "Lower 4 bits select one of 16 entries" if table_exists else "No lower-level table exists for this 16-page region"
    path_status = (f"L1[{l1}] → L2[{l2}] → PFN {pfn}" if valid else
                   (f"L1[{l1}] has no Level-2 table" if not table_exists else f"L1[{l1}] → L2[{l2}] is invalid"))

    return f'''
    <div class="single-path-title"><b>Hierarchical translation path:</b> PID {pid} · VPN {vpn} ({vpn:08b}) → {esc(path_status)}</div>
    <div class="vpn-split">
      <div class="vpn-label"><b>8-bit VPN</b><span>{vpn:08b}</span></div>
      <div class="vpn-half upper-half"><small>Upper 4 bits</small><b>{l1:04b}</b><span>L1 index = {l1}</span></div>
      <div class="vpn-half lower-half"><small>Lower 4 bits</small><b>{l2:04b}</b><span>L2 index = {l2}</span></div>
    </div>
    <div class="diagram multilevel-reference">
      <section class="memory-column"><div class="panel-title">LEVEL-1 PAGE TABLE</div><div class="panel-sub">16 directory entries · upper 4 bits choose entry {l1}</div><div class="memory-stack">{''.join(l1_rows)}</div><div class="under-label">Only populated regions point to an L2 table</div></section>
      {arrow(f'L1 index {l1}')}
      <section class="memory-column"><div class="panel-title">{esc(l2_title)}</div><div class="panel-sub">{esc(l2_sub)}</div><div class="memory-stack">{''.join(l2_rows)}</div><div class="under-label">Selected entry: L2 index {l2}</div></section>
      {arrow(result)}
      <section class="memory-column"><div class="panel-title">PHYSICAL MEMORY</div><div class="panel-sub">16 physical frames · result: {result}</div><div class="memory-stack">{physical_rows(pfn if valid else None)}</div><div class="under-label">{f'Frame {pfn} is highlighted' if valid else 'No frame is selected for an invalid translation'}</div></section>
    </div>
    <div class="multi-note"><b>Why multilevel paging saves memory:</b> the Level-1 table always has 16 directory entries, but a 16-entry Level-2 table is created only for a virtual-page region that contains at least one mapping. For PID {pid}, allocated L2 tables are: {', '.join(map(str, allocated))}.</div>
    '''


def hashed_html(pid: int, vpn: int) -> str:
    buckets = build_hash_table()
    valid, pfn, bucket_no, visited = lookup_hashed(pid, vpn, buckets)
    selected_chain = buckets[bucket_no]
    visited_ids = {(n["pid"], n["vpn"]) for n in visited}

    bucket_cards = []
    for number, chain in enumerate(buckets):
        compact_nodes = []
        for node in chain:
            match = node["pid"] == pid and node["vpn"] == vpn
            compact_nodes.append(f'<span class="bucket-mini-node {"match-node" if match else ""}">({node["pid"]}, {node["vpn"]}) → {node["pfn"]}</span>')
        content = '<span class="mini-sep">→</span>'.join(compact_nodes) if compact_nodes else '<span class="empty-node">Empty</span>'
        bucket_cards.append(f'<div class="bucket {"bucket-selected" if number == bucket_no else ""}"><div class="bucket-title">Bucket {number}</div><div class="bucket-mini-chain">{content}</div></div>')

    path_nodes = []
    for index, node in enumerate(selected_chain):
        key = (node["pid"], node["vpn"])
        match = key == (pid, vpn)
        visited_node = key in visited_ids
        state = "chain-match" if match else ("chain-visited" if visited_node else "chain-unvisited")
        label = "MATCH" if match else (f"CHECK {index + 1}" if visited_node else "NOT REACHED")
        path_nodes.append(f'<div class="hash-chain-node {state}"><small>{label}</small><b>PID {node["pid"]} · VPN {node["vpn"]}</b><span>PFN {node["pfn"]}</span></div>')
    if not path_nodes:
        path_nodes.append('<div class="hash-chain-node chain-empty"><b>Empty Bucket</b><span>No nodes to search</span></div>')
    chain_path = '<div class="hash-chain-arrow">→</div>'.join(path_nodes)

    calc_left = pid * HASH_MULTIPLIER + vpn
    result = f"Physical Frame {pfn}" if valid else "Page Not Found"
    result_detail = f"PFN {pfn} is selected" if valid else "No (PID, VPN) match in this chain"
    checked_count = len(visited)
    node_word = "node" if checked_count == 1 else "nodes"
    explanation = f"The matching node maps directly to physical frame {pfn}." if valid else "No node contained both the selected PID and VPN, so the page is not present."
    frame_text = f"Frame {pfn}" if valid else "No Frame"
    frame_class = "hash-frame-valid" if valid else "hash-frame-invalid"

    return f'''<div class="hash-key-strip">
      <div class="hash-key-box"><small>PROCESS ID</small><b>{pid}</b></div><div class="hash-plus">+</div>
      <div class="hash-key-box"><small>VIRTUAL PAGE</small><b>VPN {vpn}</b></div><div class="hash-arrow">→</div>
      <div class="hash-function-box"><small>HASH FUNCTION</small><b>({pid} × {HASH_MULTIPLIER} + {vpn}) % {BUCKET_COUNT}</b><span>{calc_left} % {BUCKET_COUNT} = <strong>{bucket_no}</strong></span></div><div class="hash-arrow">→</div>
      <div class="hash-key-box hash-selected"><small>SELECTED BUCKET</small><b>Bucket {bucket_no}</b></div>
    </div>
    <div class="hash-section-title">All 5 Hash Buckets</div><div class="hash-section-sub">The orange outline marks the bucket selected by the current PID and VPN.</div>
    <div class="bucket-board">{''.join(bucket_cards)}</div>
    <div class="hash-section-title">Collision Chain Lookup · Bucket {bucket_no}</div><div class="hash-section-sub">Nodes are compared from left to right until the exact PID + VPN pair is found.</div>
    <div class="selected-chain-wrap">{chain_path}</div>
    <div class="hash-result-flow"><div class="hash-result-label"><small>LOOKUP RESULT</small><b>{result}</b><span>{result_detail}</span></div><div class="hash-arrow">→</div><div class="hash-frame {frame_class}"><small>PHYSICAL MEMORY</small><b>{frame_text}</b></div></div>
    <div class="multi-note"><b>How the lookup worked:</b> the hash calculation selected bucket {bucket_no}. The search examined {checked_count} {node_word}. {explanation}</div>'''


def inverted_html(pid: int, vpn: int) -> str:
    rows = build_inverted_table()
    valid, pfn, examined = lookup_inverted(pid, vpn, rows)
    body = []
    for row in rows:
        match = row["pid"] == pid and row["vpn"] == vpn
        occupied = row["pid"] is not None
        cls = "selected valid" if match else ("mapped" if occupied else "invalid")
        status = "MATCH" if match else ("Occupied" if occupied else "Free")
        body.append(
            f'<div class="inv-row {cls}"><span><b>Frame {row["frame"]}</b></span>'
            f'<span>{row["pid"] if occupied else "—"}</span><span>{row["vpn"] if occupied else "—"}</span>'
            f'<span class="inv-status">{status}</span></div>'
        )

    result = f"Physical Frame {pfn}" if valid else "Page Not Found"
    result_detail = f"Matching row found at Frame {pfn}" if valid else "No row contains both the selected PID and VPN"
    row_result = f"Frame {pfn} · PID {pid} · VPN {vpn}" if valid else "No matching row"
    search_word = "row" if examined == 1 else "rows"
    return f'''
    <div class="single-path-title"><b>Global lookup path:</b> PID {pid} + VPN {vpn} → Search Inverted Page Table → {esc(row_result)} → {esc(result)}</div>
    <div class="inv-flow">
      <div class="inv-flow-box inv-key"><small>SEARCH KEY</small><b>PID {pid}</b><span>VPN {vpn}</span></div>
      <div class="inv-flow-arrow">→</div>
      <div class="inv-flow-box"><small>GLOBAL TABLE</small><b>16 frame rows</b><span>Compare PID + VPN</span></div>
      <div class="inv-flow-arrow">→</div>
      <div class="inv-flow-box {"inv-found" if valid else "inv-missing"}"><small>MATCHING ROW</small><b>{esc(row_result)}</b><span>{esc(result_detail)}</span></div>
      <div class="inv-flow-arrow">→</div>
      <div class="inv-flow-box {"inv-found" if valid else "inv-missing"}"><small>RESULT</small><b>{esc(result)}</b><span>{f"PFN {pfn}" if valid else "No physical frame"}</span></div>
    </div>
    <div class="inv-section-title">Global Inverted Page Table</div>
    <div class="inv-section-sub">One row per physical frame. The highlighted row is the exact PID + VPN match.</div>
    <div class="inverted-wrap"><div class="inv-head"><span>Physical Frame</span><span>Process ID</span><span>Virtual Page Number</span><span>Status</span></div>{''.join(body)}</div>
    <div class="multi-note"><b>How the lookup worked:</b> this educational linear search examined <b>{examined}</b> {search_word}. An inverted page table stores one global entry per physical frame, rather than 256 virtual-page entries for every process.</div>
    '''


CSS = r'''
<style>
:root { --ink:#172033; --muted:#64748b; --line:#94a3b8; --blue:#dbeafe; --blue2:#bfdbfe; --purple:#ede9fe; --green:#dcfce7; --greenline:#16a34a; --red:#fee2e2; --redline:#dc2626; --gray:#f1f5f9; --card:#ffffff; }
.block-container { max-width: 1500px; padding-top: 1.5rem; padding-bottom: 3rem; }
h1,h2,h3 { color:var(--ink); }
.hero { border:1px solid #dbe3ee; border-radius:20px; padding:28px 30px; background:linear-gradient(135deg,#f8fbff,#f7f5ff); margin-bottom:22px; box-shadow:0 8px 24px rgba(15,23,42,.06); }
.hero-top { display:flex; align-items:center; gap:10px; flex-wrap:wrap; margin-bottom:10px; }
.hero-badge { display:inline-block; padding:5px 10px; border-radius:999px; background:#e0e7ff; color:#3730a3; font-size:.74rem; font-weight:800; letter-spacing:.04em; text-transform:uppercase; }
.hero-course { color:#64748b; font-size:.82rem; font-weight:650; }
.hero h1 { margin:0; font-size:2.35rem; line-height:1.12; color:#0f172a; letter-spacing:-.025em; }
.hero h2 { margin:7px 0 0; font-size:1.05rem; font-weight:650; color:#334155; }
.hero p { margin:12px 0 0; color:var(--muted); font-size:.92rem; }
@media (prefers-color-scheme: dark) { .hero h1 { color:#0f172a; } }
.control-shell { margin:20px 0 8px; padding:18px 20px 8px; border:1px solid #cbd5e1; border-radius:16px; background:rgba(248,250,252,.72); box-shadow:0 4px 18px rgba(15,23,42,.04); }
.control-kicker { margin:0; font-size:.72rem; font-weight:850; letter-spacing:.09em; text-transform:uppercase; color:#64748b; }
.control-title { margin:3px 0 2px; font-size:1.28rem; font-weight:850; color:inherit; }
.control-help { margin:0 0 12px; color:var(--muted); font-size:.86rem; }
.binary-card { margin:5px 0 12px; padding:10px 14px; border:1px solid #cbd5e1; border-radius:10px; background:rgba(248,250,252,.62); font-size:.92rem; }
@media (prefers-color-scheme: dark) { .control-shell,.binary-card { background:rgba(30,41,59,.34); border-color:#475569; } }
.translation-summary { margin:12px 0 20px; }
.translation-summary h2 { margin:0 0 5px; font-size:1.35rem; font-weight:800; color:inherit; }
.translation-summary p { margin:0; font-size:1rem; font-weight:650; color:inherit; }
.translation-summary .ok { color:#22c55e; }
.translation-summary .miss { color:#f59e0b; }
.legend { display:flex; flex-wrap:wrap; gap:14px; font-size:.86rem; color:var(--muted); margin:8px 0 16px; }
.legend span { display:flex; align-items:center; gap:6px; }.swatch { width:16px;height:16px;border:1px solid var(--line);display:inline-block;border-radius:3px; }.swatch.sel{background:#fef3c7;border:2px solid #d97706}.swatch.map{background:var(--blue)}.swatch.inv{background:var(--gray)}
/* Academic tab navigation */
.stTabs [data-baseweb="tab-list"] { gap:6px; border-bottom:1px solid #cbd5e1; padding-bottom:0; }
.stTabs [data-baseweb="tab"] { height:46px; padding:0 16px; border-radius:9px 9px 0 0; font-weight:750; background:transparent; }
.stTabs [aria-selected="true"] { background:rgba(219,234,254,.7); color:#1d4ed8; }
.stTabs [data-baseweb="tab-highlight"] { height:3px; border-radius:3px 3px 0 0; }
.diagram { display:grid; align-items:start; gap:14px; margin:14px 0 8px; overflow-x:auto; padding:4px; }
.three-col { grid-template-columns:minmax(220px,1fr) 118px minmax(270px,1.12fr) 118px minmax(250px,1fr); }
.single-path-title { margin:12px 0 16px; padding:10px 14px; text-align:center; border-top:1px solid #cbd5e1; border-bottom:1px solid #cbd5e1; font-size:.9rem; }
.reference-layout { align-items:center; padding:8px 2px 14px; }
.memory-column { min-width:0; }
.memory-column .panel-title { font-size:.92rem; margin-bottom:2px; }
.memory-column .memory-stack { box-shadow:0 3px 10px rgba(15,23,42,.05); }
.page-table-column .memory-stack { border-top:0; }
.under-label { text-align:center; margin-top:8px; font-size:.76rem; color:var(--muted); font-weight:650; }
.reference-layout .arrow-wrap { min-height:110px; }
.reference-layout .arrow-line { width:86px; height:3px; background:#334155; }
.reference-layout .arrow-head { color:#334155; font-size:21px; }
.reference-layout .arrow-label { top:27px; width:112px; font-size:.72rem; font-weight:750; color:#475569; }

.vpn-split{display:flex;justify-content:center;align-items:stretch;margin:12px auto 18px;max-width:700px}.vpn-split>div{border:1px solid #64748b;padding:10px 16px;background:white}.vpn-label{display:flex;flex-direction:column;justify-content:center;border-radius:10px 0 0 10px!important;background:#f8fafc!important}.vpn-label span{font-family:monospace;font-weight:900;font-size:1.05rem}.vpn-half{min-width:180px;text-align:center;display:flex;flex-direction:column}.vpn-half b{font-family:monospace;font-size:1.25rem}.vpn-half small,.vpn-half span{font-size:.7rem;color:var(--muted)}.upper-half{background:var(--blue)!important}.lower-half{background:var(--purple)!important;border-radius:0 10px 10px 0}.multilevel-reference{grid-template-columns:minmax(250px,1fr) 110px minmax(280px,1.08fr) 110px minmax(250px,1fr);align-items:center;padding:8px 2px 14px}.multilevel-reference .arrow-line{width:80px;height:3px;background:#334155}.multilevel-reference .arrow-head{font-size:21px;color:#334155}.multilevel-reference .arrow-label{top:27px;font-weight:750;color:#475569}.multi-note{margin:14px 0;padding:11px 14px;border-left:4px solid #2563eb;background:#eff6ff;border-radius:0 8px 8px 0;font-size:.84rem;color:#334155}
.multi-grid { grid-template-columns:repeat(3,minmax(260px,1fr)); }
.panel { background:var(--card); border:1px solid #cbd5e1; border-radius:12px; padding:12px; box-shadow:0 4px 16px rgba(15,23,42,.05); min-width:0; }
.panel-title { text-align:center; font-weight:900; letter-spacing:.04em; color:#111827; }.panel-sub { text-align:center; color:var(--muted); font-size:.8rem; margin:3px 0 10px; }
.memory-stack { border:1px solid #64748b; }.mem-row,.table-row { min-height:34px; display:grid; align-items:center; border-bottom:1px solid #94a3b8; background:white; }.mem-row:last-child,.table-row:last-child{border-bottom:0}.mem-row{grid-template-columns:48px 1fr}.mem-row .idx{height:100%;display:flex;align-items:center;justify-content:center;background:var(--purple);border-right:1px solid #94a3b8;font-weight:800}.mem-row>span:last-child{padding:4px 9px}.mem-row small{display:block;color:var(--muted);font-size:.7rem}.table-row{grid-template-columns:1fr 1fr;padding:4px 9px;font-size:.82rem}.table-row span:last-child{text-align:right;font-weight:700}.table-head{display:grid;grid-template-columns:1fr 1fr;background:#e2e8f0;padding:7px 9px;font-size:.75rem;font-weight:900;border:1px solid #64748b;border-bottom:0}.table-head span:last-child{text-align:right}
.mapped { background:var(--blue)!important; }.invalid { background:var(--gray)!important;color:#64748b; }.selected { outline:3px solid #d97706!important; outline-offset:-3px; background:#fef3c7!important; color:#111827!important; position:relative; z-index:2; }.selected.valid { box-shadow:inset 6px 0 var(--greenline); }.selected.invalid { box-shadow:inset 6px 0 var(--redline); }
.arrow-wrap { position:relative; display:flex; align-items:center; justify-content:center; min-height:80px; align-self:center; }.arrow-line{height:2px;background:#475569;width:70px}.arrow-head{font-size:18px;color:#475569;margin-left:-2px}.arrow-label{position:absolute;top:15px;width:100px;text-align:center;font-size:.7rem;color:var(--muted);line-height:1.1}.v-arrow{display:inline-flex;flex-direction:column;align-items:center;margin:0 8px;color:#475569;vertical-align:middle}.v-arrow span{font-size:22px;line-height:18px}.v-arrow small{font-size:.62rem;color:var(--muted)}
.bit-strip { display:flex; justify-content:center; align-items:stretch; gap:0; margin:12px auto; max-width:720px; }.bit-strip>div{border:1px solid #64748b;padding:12px 16px;background:white}.bit-strip>div:first-child{border-radius:10px 0 0 10px;background:#f8fafc}.bit-strip>div:last-child{border-radius:0 10px 10px 0}.bits{font-family:monospace;font-size:1.2rem;font-weight:900;text-align:center}.bits small{font-family:sans-serif;display:block;font-size:.68rem;font-weight:500;color:var(--muted);margin-top:4px}.upper{background:var(--blue)!important}.lower{background:var(--purple)!important}.flow-caption{text-align:center;background:#f8fafc;border:1px dashed #94a3b8;border-radius:10px;padding:9px;margin:8px 0 14px;font-size:.82rem}
.lookup-flow{display:flex;align-items:center;justify-content:center;gap:8px;flex-wrap:wrap;margin:14px 0 18px}.lookup-flow .arrow-wrap{min-height:60px;width:92px}.flow-box{border:1px solid #94a3b8;background:white;border-radius:10px;padding:12px 16px;text-align:center;min-width:145px;font-size:.84rem}.success-box{background:var(--green);border:2px solid var(--greenline)}.danger-box{background:var(--red);border:2px solid var(--redline)}
.hash-key-strip{display:flex;align-items:stretch;justify-content:center;gap:10px;flex-wrap:wrap;margin:16px 0 24px}.hash-key-box,.hash-function-box{border:1px solid #94a3b8;border-radius:12px;background:#fff;padding:12px 16px;min-width:130px;text-align:center;display:flex;flex-direction:column;justify-content:center}.hash-key-box small,.hash-function-box small,.hash-result-label small,.hash-frame small{font-size:.66rem;font-weight:800;letter-spacing:.08em;color:#64748b}.hash-key-box b{font-size:1.05rem;color:#172033}.hash-function-box{min-width:250px;background:#eef2ff;border-color:#818cf8}.hash-function-box b{font-size:.9rem;color:#312e81}.hash-function-box span{font-size:.78rem;margin-top:4px;color:#475569}.hash-selected{background:#fffbeb;border:2px solid #d97706}.hash-plus,.hash-arrow{align-self:center;font-size:1.5rem;font-weight:800;color:#64748b}.hash-section-title{text-align:center;font-weight:850;font-size:1rem;color:#172033;margin-top:18px}.hash-section-sub{text-align:center;font-size:.78rem;color:#64748b;margin:3px 0 12px}.bucket-board{display:grid;grid-template-columns:repeat(5,minmax(170px,1fr));gap:10px;overflow-x:auto;padding:2px}.bucket{border:1px solid #94a3b8;border-radius:10px;padding:10px;background:#f8fafc;min-width:170px}.bucket-title{text-align:center;font-weight:850;margin-bottom:8px;color:#334155}.bucket-selected{border:3px solid #d97706;background:#fffbeb;box-shadow:0 4px 12px rgba(217,119,6,.12)}.bucket-mini-chain{display:flex;flex-direction:column;gap:5px;align-items:stretch}.bucket-mini-node{border:1px solid #cbd5e1;border-radius:7px;padding:6px;text-align:center;font-size:.7rem;background:#fff}.bucket-mini-node.match-node{background:#dcfce7;border:2px solid #16a34a;font-weight:800}.mini-sep{text-align:center;color:#64748b;font-weight:800}.empty-node{text-align:center;color:var(--muted);padding:8px}.selected-chain-wrap{display:flex;align-items:center;justify-content:center;gap:9px;overflow-x:auto;padding:14px 8px 18px}.hash-chain-node{min-width:155px;border:1px solid #94a3b8;border-radius:10px;padding:10px 12px;background:#fff;text-align:center;display:flex;flex-direction:column;gap:3px}.hash-chain-node small{font-size:.62rem;font-weight:900;letter-spacing:.08em;color:#64748b}.hash-chain-node b{font-size:.78rem;color:#172033}.hash-chain-node span{font-size:.72rem;color:#475569}.chain-visited{background:#fff7ed;border:2px solid #fb923c}.chain-match{background:#dcfce7;border:3px solid #16a34a;box-shadow:0 4px 12px rgba(22,163,74,.12)}.chain-unvisited{opacity:.55;background:#f8fafc}.chain-empty{background:#fee2e2;border:2px solid #dc2626}.hash-chain-arrow{font-size:1.35rem;font-weight:900;color:#64748b;flex:0 0 auto}.hash-result-flow{display:flex;align-items:stretch;justify-content:center;gap:12px;flex-wrap:wrap;margin:8px 0 14px}.hash-result-label,.hash-frame{min-width:210px;border-radius:12px;padding:12px 18px;text-align:center;display:flex;flex-direction:column;justify-content:center;border:1px solid #94a3b8;background:#fff}.hash-result-label b{font-size:1rem;color:#172033}.hash-result-label span{font-size:.75rem;color:#64748b}.hash-frame-valid{background:#dcfce7;border:3px solid #16a34a}.hash-frame-invalid{background:#fee2e2;border:2px solid #dc2626}
.inv-flow{display:flex;align-items:stretch;justify-content:center;gap:10px;flex-wrap:wrap;margin:16px 0 22px}.inv-flow-box{min-width:170px;border:1px solid #94a3b8;border-radius:11px;background:#fff;padding:11px 14px;text-align:center;display:flex;flex-direction:column;justify-content:center}.inv-flow-box small{font-size:.64rem;font-weight:900;letter-spacing:.08em;color:#64748b}.inv-flow-box b{font-size:.86rem;color:#172033}.inv-flow-box span{font-size:.72rem;color:#64748b;margin-top:2px}.inv-key{background:#dbeafe;border:2px solid #3b82f6}.inv-found{background:#dcfce7;border:2px solid #16a34a}.inv-missing{background:#fee2e2;border:2px solid #dc2626}.inv-flow-arrow{align-self:center;font-size:1.45rem;font-weight:900;color:#64748b}.inv-section-title{text-align:center;font-size:1rem;font-weight:900;color:#172033}.inv-section-sub{text-align:center;font-size:.78rem;color:#64748b;margin:3px 0 10px}.inverted-wrap{max-width:900px;margin:0 auto;border:1px solid #64748b;box-shadow:0 3px 12px rgba(15,23,42,.06)}.inv-head,.inv-row{display:grid;grid-template-columns:1.05fr 1fr 1.35fr .8fr;text-align:center;align-items:center}.inv-head{background:#cbd5e1;font-weight:900;font-size:.8rem}.inv-head span,.inv-row span{padding:7px;border-right:1px solid #94a3b8}.inv-head span:last-child,.inv-row span:last-child{border-right:0}.inv-row{border-top:1px solid #94a3b8;font-size:.8rem;min-height:35px}.inv-status{font-size:.68rem;font-weight:850;letter-spacing:.03em}
.compare-cards{display:grid;grid-template-columns:repeat(4,minmax(210px,1fr));gap:12px}.compare-card{border:1px solid #cbd5e1;border-radius:12px;padding:14px;background:white}.compare-card h4{margin:0 0 8px}.metric{font-size:1.6rem;font-weight:900;color:#1d4ed8}.compare-card p{font-size:.82rem;color:#475569;margin:6px 0}
@media(max-width:1050px){.three-col{grid-template-columns:minmax(220px,1fr) 70px minmax(250px,1fr);}.multilevel-reference{grid-template-columns:minmax(230px,1fr) 70px minmax(250px,1fr);}.multilevel-reference .arrow-wrap:nth-of-type(2),.multilevel-reference section:last-child{grid-column:auto}.three-col .arrow-wrap:nth-of-type(2),.three-col section:last-child{grid-column:auto}.multi-grid{grid-template-columns:1fr}.bucket-board{grid-template-columns:repeat(5,190px)}.compare-cards{grid-template-columns:repeat(2,1fr)}}
@media(max-width:760px){.three-col,.multilevel-reference{display:flex;flex-direction:column}.multilevel-reference .arrow-wrap{transform:rotate(90deg);height:60px;width:100%}.vpn-split{overflow-x:auto;justify-content:flex-start}.vpn-half{min-width:150px}.three-col .arrow-wrap{transform:rotate(90deg);height:60px;width:100%}.compare-cards{grid-template-columns:1fr}.bit-strip{overflow-x:auto;justify-content:flex-start}}

/* Final visual consistency pass */
html { scroll-behavior:smooth; }
.block-container { max-width:1420px; padding-left:2rem; padding-right:2rem; }
.hero { padding:25px 28px; margin-bottom:18px; }
.hero h1 { font-size:2.2rem; }
.control-shell { margin-top:16px; padding:16px 18px 7px; }
.translation-summary { margin:10px 0 14px; padding:0 2px; }
.translation-summary h2 { font-size:1.22rem; margin-bottom:3px; }
.binary-card { margin-bottom:10px; }
.legend { margin:6px 0 14px; }
.stTabs [data-baseweb="tab-list"] { overflow-x:auto; scrollbar-width:thin; }
.stTabs [data-baseweb="tab"] { min-width:max-content; font-size:.88rem; }
[data-testid="stHeadingWithActionElements"] { margin-top:.35rem; }
.stTabs [data-baseweb="tab-panel"] h2 { margin-top:.8rem; margin-bottom:.25rem; font-size:1.55rem; }
.stTabs [data-baseweb="tab-panel"] > div > div > p { color:var(--muted); max-width:1050px; }
.single-path-title { border:1px solid #cbd5e1; border-radius:9px; background:#f8fafc; margin-top:10px; }
.panel-title,.hash-section-title { letter-spacing:.025em; }
.memory-stack,.inverted-wrap { border-radius:6px; overflow:hidden; }
.multi-note,.note { line-height:1.5; }
.note { max-width:820px; margin:12px auto 0; padding:10px 13px; border-left:4px solid #64748b; background:#f8fafc; border-radius:0 8px 8px 0; font-size:.83rem; color:#475569; }
.inverted-wrap { box-shadow:0 3px 10px rgba(15,23,42,.05); }
.compare-card { box-shadow:0 3px 12px rgba(15,23,42,.04); }
.stExpander { margin-top:10px; }
@media (prefers-color-scheme: dark) {
  .single-path-title,.note { background:rgba(30,41,59,.38); border-color:#475569; color:#cbd5e1; }
  .multi-note { background:rgba(30,58,138,.20); color:#cbd5e1; }
}
@media(max-width:900px){
  .block-container{padding-left:1rem;padding-right:1rem}.hero{padding:21px 20px}.hero h1{font-size:1.85rem}
  .stTabs [data-baseweb="tab"]{padding:0 12px;font-size:.82rem}.compare-cards{grid-template-columns:1fr 1fr}
}
@media(max-width:600px){
  .block-container{padding-left:.75rem;padding-right:.75rem}.hero h1{font-size:1.65rem}.hero h2{font-size:.95rem}
  .compare-cards{grid-template-columns:1fr}.translation-summary h2{font-size:1.12rem}.binary-card{font-size:.82rem;line-height:1.65}
}
</style>
'''


def render_result(pid: int, vpn: int, pfn: Optional[int], heading: bool = False):
    title = '<h2>Current Address Translation</h2>' if heading else ''
    if pfn is None:
        result = f'<p class="miss">PID {pid} · VPN {vpn} → Page Not Present</p>'
    else:
        result = f'<p class="ok">PID {pid} · VPN {vpn} → Physical Frame {pfn}</p>'
    st.markdown(f'<div class="translation-summary">{title}{result}</div>', unsafe_allow_html=True)


def main():
    st.set_page_config(page_title="Page Table Structure Simulator", page_icon="🧠", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown('''<div class="hero"><div class="hero-top"><span class="hero-badge">Operating Systems Mini PBL · Project 2</span><span class="hero-course">Virtual Memory &amp; Address Translation</span></div><h1>Page Table Structure Simulator</h1><h2>Comparative Simulation of Four Page-Table Organisations</h2><p>Select a process and virtual page below, then follow the same address translation through Single-Level, Multilevel, Hashed, and Inverted page tables.</p></div>''', unsafe_allow_html=True)

    st.markdown('<div class="control-shell"><p class="control-kicker">Translation Controls</p><h3 class="control-title">Select Translation Input</h3><p class="control-help">Choose one process and virtual page. The same input is applied instantly to all four page-table structures.</p></div>', unsafe_allow_html=True)
    control1, control2 = st.columns(2, gap="medium")
    with control1:
        pid = st.selectbox("Process ID", [101, 202], format_func=lambda x: f"PID {x}", help="Select the process whose virtual address space you want to inspect.")
    with control2:
        vpn = int(st.number_input("Virtual Page Number (VPN)", min_value=0, max_value=255, value=3, step=1, help="Enter any virtual page from 0 to 255."))

    valid, pfn = lookup_single(pid, vpn)
    render_result(pid, vpn, pfn, heading=True)
    st.markdown(f'<div class="binary-card"><strong>8-bit VPN:</strong> <code>{vpn:08b}</code> &nbsp;&nbsp; <strong>Upper 4 bits:</strong> <code>{vpn >> 4:04b}</code> = {vpn >> 4} &nbsp;&nbsp; <strong>Lower 4 bits:</strong> <code>{vpn & 15:04b}</code> = {vpn & 15}</div>', unsafe_allow_html=True)
    st.markdown('''<div class="legend"><span><i class="swatch sel"></i>Selected lookup path</span><span><i class="swatch map"></i>Mapped / valid</span><span><i class="swatch inv"></i>Invalid / not allocated</span></div>''', unsafe_allow_html=True)

    tab1, tab2, tab3, tab4, tab5 = st.tabs(["1 · Single-Level", "2 · Multilevel", "3 · Hashed", "4 · Inverted", "5 · Comparison"])

    with tab1:
        st.header("Single-Level Page Table")
        st.write("The VPN directly indexes one 256-entry page table. The diagram shows only the selected 16-page region so the translation remains readable.")
        st.markdown(single_level_html(pid, vpn), unsafe_allow_html=True)
        with st.expander("View valid mappings for the selected process"):
            st.dataframe([{"VPN": page, "PFN": frame, "Status": "Valid"} for page, frame in sorted(PROCESS_MAPS[pid].items())], hide_index=True, use_container_width=True)

    with tab2:
        st.header("Multilevel (Hierarchical) Page Table")
        st.write("The 8-bit VPN is split into two 4-bit indexes. Level 1 selects a Level-2 table; Level 2 selects the final page entry.")
        st.markdown(multilevel_html(pid, vpn), unsafe_allow_html=True)
        m_valid, m_pfn, l1, l2, allocated = lookup_multilevel(pid, vpn)

    with tab3:
        st.header("Hashed Page Table")
        st.write("The pair (PID, VPN) is hashed to one of five buckets. Entries that hash to the same bucket form a collision chain.")
        st.markdown(hashed_html(pid, vpn), unsafe_allow_html=True)
        h_valid, h_pfn, bucket, visited = lookup_hashed(pid, vpn)
        st.code(f"({pid} × 3 + {vpn}) % 5 = {bucket}")

    with tab4:
        st.header("Inverted Page Table")
        st.write("One global table represents physical memory: each of the 16 rows corresponds to exactly one physical frame and records its owning PID and VPN.")
        st.markdown(inverted_html(pid, vpn), unsafe_allow_html=True)
        i_valid, i_pfn, _ = lookup_inverted(pid, vpn)

    with tab5:
        st.header("Structure and Storage Comparison")
        allocated_count = len({page >> 4 for page in PROCESS_MAPS[pid]})
        node_count = sum(len(chain) for chain in build_hash_table())
        st.markdown(f'''<div class="compare-cards">
          <div class="compare-card"><h4>Single-Level</h4><div class="metric">256</div><p>entries per process</p><p>Simple direct indexing, but reserves a slot for every virtual page.</p></div>
          <div class="compare-card"><h4>Multilevel</h4><div class="metric">{16 + allocated_count * 16}</div><p>entries for PID {pid}: 16 L1 + {allocated_count} × 16 L2</p><p>Allocates lower-level tables only for populated 16-page regions.</p></div>
          <div class="compare-card"><h4>Hashed</h4><div class="metric">{BUCKET_COUNT} + {node_count}</div><p>5 bucket heads + {node_count} mapping nodes</p><p>Hashes PID + VPN, then follows a collision chain.</p></div>
          <div class="compare-card"><h4>Inverted</h4><div class="metric">16</div><p>global frame entries</p><p>One entry per physical frame, independent of virtual address-space size.</p></div>
        </div>''', unsafe_allow_html=True)
        st.caption("These are conceptual entry counts for this educational model, not byte-level memory measurements. Hashed bucket heads and mapping nodes are structurally different from page-table entries.")
        comparison = [
            {"Structure": "Single-Level", "Lookup idea": "VPN directly indexes table", "Main trade-off": "Very simple; full 256-entry table per process"},
            {"Structure": "Multilevel", "Lookup idea": "Upper 4 bits → L1; lower 4 bits → L2", "Main trade-off": "Extra lookup level; saves space for sparse regions"},
            {"Structure": "Hashed", "Lookup idea": "Hash (PID, VPN), then search bucket chain", "Main trade-off": "Compact mappings; collisions add comparisons"},
            {"Structure": "Inverted", "Lookup idea": "Search global rows for (PID, VPN)", "Main trade-off": "Only 16 frame rows; lookup needs matching/search support"},
        ]
        st.dataframe(comparison, hide_index=True, use_container_width=True)

    with st.expander("Project data and consistency check"):
        st.write("Fixed sparse mappings used by every structure:")
        st.json({str(pid_key): mappings for pid_key, mappings in PROCESS_MAPS.items()})
        results = all_lookup_results(pid, vpn)
        st.write("Current lookup result in all four structures:")
        st.dataframe([{"Structure": name, "Result": f"PFN {value}" if value is not None else "Page Not Present"} for name, value in results.items()], hide_index=True, use_container_width=True)
        if len(set(results.values())) == 1:
            st.success("Consistency check passed: all four structures agree for the current PID and VPN.")
        else:
            st.error("Consistency check failed. The four lookup algorithms do not agree.")

    st.caption("Educational simulation only: no TLB, page replacement, disk paging, or hardware timing is modelled.")


if __name__ == "__main__":
    main()
