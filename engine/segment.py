"""Stage 1B: Sessionization, F9 friction scoring, 180d decay, sealed-eval firewall, and LLM pre-slicing.

Public API:
- build_sessions(messages: list[dict], gap_minutes: int = 45) -> list[dict]
- compute_friction_score(session: dict, target_sender: str) -> float
- partition_sessions(sessions: list[dict], config: dict) -> tuple[list[dict], list[dict]]
- export_pass1_sample(high_signal: list[dict], target_sender: str, count: int = 30) -> str
- export_pass2_chunks(high_signal: list[dict], max_chars_per_chunk: int = 20000) -> tuple[list[tuple[str, str]], dict]
"""

from __future__ import annotations

import math
import random
import re
from typing import Any

STANCE_MARKERS_RE = re.compile(
    r"(但是|不过|其实|我觉得|说白了|问题在于|离谱|笑死|不是吧|凭什么|难道|为什么|怎么看|建议|\?|？)"
)
PRO_FORMA_CONTRAST_RE = re.compile(r"(确实|是啊|理解|道理我都懂|没错).{0,12}(但是|不过|问题在于|可是|但)")
SECOND_PERSON_PUSHBACK_RE = re.compile(r"(你别|你不懂|你觉得|凭什么|难道|别跟我说|你确定)")
ADVICE_MARKER_RE = re.compile(r"(建议你|你可以|不如|要不|我觉得你应该|试试)")
MINIMAL_RESISTANCE_SET = {"嗯", "行吧", "知道了", "好吧", "随你", "哦"}


def build_sessions(messages: list[dict[str, Any]], gap_minutes: int = 45) -> list[dict[str, Any]]:
    """Group chronologically sorted messages into sessions separated by silence gaps."""
    if not messages:
        return []
    gap_sec = gap_minutes * 60
    raw_groups: list[list[dict[str, Any]]] = [[messages[0]]]
    for msg in messages[1:]:
        if msg["ts"] - raw_groups[-1][-1]["ts"] > gap_sec:
            raw_groups.append([msg])
        else:
            raw_groups[-1].append(msg)

    sessions: list[dict[str, Any]] = []
    for idx, group in enumerate(raw_groups, start=1):
        text_msgs = [m for m in group if m["msg_type"] == "text"]
        if len(text_msgs) < 2 or len({m["sender"] for m in text_msgs}) < 2:
            continue
        sessions.append({
            "session_id": f"S{idx:05d}",
            "start_ts": text_msgs[0]["ts"],
            "end_ts": text_msgs[-1]["ts"],
            "start_iso": text_msgs[0]["iso_time"],
            "turn_count": len(text_msgs),
            "messages": text_msgs,
        })
    return sessions


def compute_friction_score(session: dict[str, Any], target_sender: str) -> float:
    """Compute F9 dispreferred-response / advice-resistance friction score S_fric."""
    msgs = session["messages"]
    score = 0.0
    cross_dts: list[float] = []
    for prev, curr in zip(msgs, msgs[1:]):
        if prev["sender"] != target_sender and curr["sender"] == target_sender:
            if "ts" in prev and "ts" in curr:
                dt = curr["ts"] - prev["ts"]
                if 0 <= dt <= 3600:
                    cross_dts.append(dt)
            if (len(prev["text"]) >= 20 or ADVICE_MARKER_RE.search(prev["text"])) and curr["text"].strip() in MINIMAL_RESISTANCE_SET:
                score += 6.0

    if len(cross_dts) >= 2:
        med_dt = max(sorted(cross_dts)[len(cross_dts) // 2], 5.0)
        if any(dt > 3.0 * med_dt and dt >= 60.0 for dt in cross_dts):
            score += 4.0

    for msg in msgs:
        if msg["sender"] != target_sender:
            continue
        text = msg["text"]
        if PRO_FORMA_CONTRAST_RE.search(text):
            score += 5.0
        if SECOND_PERSON_PUSHBACK_RE.search(text):
            score += 3.5
    return round(score, 2)


def _score_session(session: dict[str, Any], target_sender: str, latest_ts: float, friction_score: float) -> float:
    msgs = session["messages"]
    target_texts = [m["text"] for m in msgs if m["sender"] == target_sender]
    if not target_texts:
        return 0.0

    total_target_chars = sum(len(t) for t in target_texts)
    stance_hits = min(sum(1 for t in target_texts if STANCE_MARKERS_RE.search(t)), 8)
    capped_fric = min(friction_score, 20.0)
    base_score = min(len(msgs), 30) * 1.2 + min(total_target_chars, 600) * 0.08 + stance_hits * 4.0 + capped_fric * 1.5

    age_days = max(0.0, (latest_ts - session["end_ts"]) / 86400.0)
    decay = max(0.25, math.exp(-math.log(2.0) * age_days / 180.0))
    return round(base_score * decay, 2)


def _slim_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    slimmed: list[dict[str, Any]] = []
    for m in messages:
        row: dict[str, Any] = {"iso_time": m["iso_time"], "sender": m["sender"], "text": m["text"]}
        if m.get("quote"):
            row["quote"] = m["quote"]
        slimmed.append(row)
    return slimmed


def _alloc_era_quotas(total: int, recent_avail: int, early_avail: int, early_ratio: float = 0.25) -> tuple[int, int]:
    """Reserve early_ratio for early era and backfill shortfall from the other era."""
    cap = min(max(0, total), recent_avail + early_avail)
    n_early = min(early_avail, int(round(cap * early_ratio)))
    n_recent = min(recent_avail, cap - n_early)
    rem = cap - (n_recent + n_early)
    if rem > 0:
        add_early = min(early_avail - n_early, rem)
        n_early += add_early
        n_recent += min(recent_avail - n_recent, rem - add_early)
    return n_recent, n_early


def partition_sessions(sessions: list[dict[str, Any]], config: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Score sessions with era-quota pools (25% early floor), seal blind-eval, return (high_signal, sealed_eval)."""
    if not sessions:
        return [], []

    target_sender = str(config["target_sender"])
    recent_days = int(config.get("recent_window_days", 365))
    max_high = int(config.get("max_high_signal_sessions", 160))
    sealed_count = int(config.get("sealed_eval_count", 18))
    rng = random.Random(int(config.get("random_seed", 42)))

    latest_ts = max(s["end_ts"] for s in sessions)
    cutoff_ts = latest_ts - recent_days * 86400

    scored: list[dict[str, Any]] = []
    for s in sessions:
        fric = compute_friction_score(s, target_sender)
        score = _score_session(s, target_sender, latest_ts, fric)
        if score <= 0:
            continue
        item = dict(s)
        item["messages"] = _slim_messages(s["messages"])
        item["era"] = "recent" if s["end_ts"] >= cutoff_ts else "early"
        item["friction_score"] = fric
        item["signal_score"] = score
        scored.append(item)

    scored.sort(key=lambda x: x["signal_score"], reverse=True)
    recent_all = [s for s in scored if s["era"] == "recent"]
    early_all = [s for s in scored if s["era"] == "early"]

    s_rec, s_ear = _alloc_era_quotas(sealed_count, len(recent_all), len(early_all), 0.25)
    h_rec_plan, h_ear_plan = _alloc_era_quotas(max_high, len(recent_all), len(early_all), 0.25)
    recent_pool = recent_all[: max(h_rec_plan + s_rec, s_rec * 2)]
    early_pool = early_all[: max(h_ear_plan + s_ear, s_ear * 2)]

    sealed: list[dict[str, Any]] = []
    if s_rec:
        sealed.extend(rng.sample(recent_pool, s_rec))
    if s_ear:
        sealed.extend(rng.sample(early_pool, s_ear))

    sealed_ids = {s["session_id"] for s in sealed}
    rem_recent = [s for s in recent_all if s["session_id"] not in sealed_ids]
    rem_early = [s for s in early_all if s["session_id"] not in sealed_ids]
    h_rec, h_ear = _alloc_era_quotas(max_high, len(rem_recent), len(rem_early), 0.25)
    high_signal = sorted(rem_recent[:h_rec] + rem_early[:h_ear], key=lambda x: x["signal_score"], reverse=True)
    return high_signal, sealed


def _format_quote(quote: Any) -> str:
    if isinstance(quote, str):
        q = quote.strip()
    elif isinstance(quote, dict):
        sp = str(quote.get("speaker") or "").strip()
        qt = str(quote.get("text") or "").strip()
        q = f"{sp}: {qt}" if sp and qt else (qt or sp)
    else:
        q = ""
    return q[:57] + "..." if len(q) > 60 else q


def _format_session_compact(session: dict[str, Any], max_msgs: int | None = None) -> str:
    ym = str(session.get("start_iso", ""))[:7]
    era = session.get("era", "unknown")
    fric = float(session.get("friction_score", 0.0))
    lines = [f"[{session['session_id']} | {ym} | era={era} | fric={fric:.1f}]"]
    msgs = session["messages"]
    if max_msgs and len(msgs) > max_msgs:
        head = max_msgs // 2
        tail = max_msgs - head
        omitted = len(msgs) - head - tail
        chosen: list[dict[str, Any] | None] = [*msgs[:head], None, *msgs[-tail:]]
    else:
        omitted = 0
        chosen = list(msgs)
    for m in chosen:
        if m is None:
            lines.append(f"[... 省略中间 {omitted} 条消息 ...]")
            continue
        q_str = _format_quote(m.get("quote")) if m.get("quote") else ""
        suffix = f" [回: {q_str}]" if q_str else ""
        lines.append(f"{m['sender']}: {m['text']}{suffix}")
    return "\n".join(lines)


def export_pass1_sample(high_signal: list[dict[str, Any]], target_sender: str, count: int = 30) -> str:
    """Stratified export of up to `count` sessions (default 30: 22 recent + 8 early, high-friction first)."""
    if not high_signal or count <= 0:
        return ""
    rank_key = lambda s: (float(s.get("friction_score", 0.0)), float(s.get("signal_score", 0.0)))
    recent_s = sorted([s for s in high_signal if s.get("era") == "recent"], key=rank_key, reverse=True)
    early_s = sorted([s for s in high_signal if s.get("era") != "recent"], key=rank_key, reverse=True)

    n_recent, n_early = _alloc_era_quotas(count, len(recent_s), len(early_s), 0.25)
    picked = recent_s[:n_recent] + early_s[:n_early]
    picked.sort(key=lambda s: s["start_ts"])
    header = f"# Pass 1 Stratified Sample (target={target_sender}, sessions={len(picked)})\n\n"
    return header + "\n\n".join(_format_session_compact(s, max_msgs=30) for s in picked) + "\n"


def _fit_session_text(text: str, max_chars: int) -> str:
    if len(text) <= max_chars:
        return text
    marker = "\n[... truncated ...]"
    budget = max(0, max_chars - len(marker))
    out: list[str] = []
    used = 0
    for line in text.splitlines():
        add = len(line) + (1 if out else 0)
        if used + add > budget:
            break
        out.append(line)
        used += add
    return ("\n".join(out) + marker)[:max_chars]


def export_pass2_chunks(
    high_signal: list[dict[str, Any]],
    max_chars_per_chunk: int = 20000,
) -> tuple[list[tuple[str, str]], dict[str, Any]]:
    """Pack high-signal sessions chronologically into <= max_chars_per_chunk text files + manifest."""
    ordered = sorted(high_signal, key=lambda s: s["start_ts"])
    chunks: list[tuple[str, str]] = []
    manifest_chunks: list[dict[str, Any]] = []
    curr_blocks: list[str] = []
    curr_sessions: list[dict[str, Any]] = []
    curr_len = 0

    def _flush() -> None:
        nonlocal curr_blocks, curr_sessions, curr_len
        if not curr_blocks:
            return
        fname = f"chunk_{len(chunks) + 1:02d}.txt"
        body = "\n\n".join(curr_blocks) + "\n"
        chunks.append((fname, body))
        manifest_chunks.append({
            "filename": fname,
            "start_month": str(curr_sessions[0]["start_iso"])[:7],
            "end_month": str(curr_sessions[-1]["start_iso"])[:7],
            "session_count": len(curr_sessions),
            "session_ids": [s["session_id"] for s in curr_sessions],
            "char_count": len(body),
        })
        curr_blocks, curr_sessions, curr_len = [], [], 0

    for s in ordered:
        block = _fit_session_text(_format_session_compact(s), max_chars_per_chunk - 1)
        sep = 2 if curr_blocks else 0
        if curr_blocks and curr_len + sep + len(block) + 1 > max_chars_per_chunk:
            _flush()
            sep = 0
        curr_blocks.append(block)
        curr_sessions.append(s)
        curr_len += sep + len(block)
    _flush()

    manifest = {
        "total_sessions": len(ordered),
        "total_chunks": len(chunks),
        "max_chars_per_chunk": max_chars_per_chunk,
        "chunks": manifest_chunks,
    }
    return chunks, manifest
