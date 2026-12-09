"""Stage 1A: Deterministic IM stylometry, dyadic coordination, and temporal decay (F1-F12).

Public API:
- compute_stylometry(messages: list[dict], target_sender: str, recent_window_days: int = 365) -> dict
- render_stylometry_brief(report: dict) -> str
"""

from __future__ import annotations

import math
import re
from collections import Counter
from datetime import datetime
from typing import Any

from engine.normalize import is_pure_ellipsis

PUNCT_CHARS = set("。！？!?.,~～…；;：:()（）")
ELONGATION_RE = re.compile(r"(.)\1{2,}")
MULTI_Q_EXCL_RE = re.compile(r"([?？]{2,}|[!！]{2,})")
HAHA_RUN_RE = re.compile(r"哈{2,}")
WECHAT_EMOJI_RE = re.compile(r"\[[\u4e00-\u9fffA-Za-z0-9_]{1,8}\]")

FUNCTION_WORD_CLASSES: dict[str, tuple[str, ...]] = {
    "pronoun": ("我", "你", "他", "她", "咱们", "自己"),
    "negator": ("不", "没", "别", "并非", "算了"),
    "modal_hedge": ("可能", "大概", "应该", "也许", "好像", "感觉"),
    "discourse": ("其实", "说白了", "反正", "不过", "但是", "所以"),
    "conjunction": ("然后", "而且", "或者", "如果", "因为", "虽然"),
    "preposition": ("把", "被", "对", "给", "跟", "关于"),
    "aspect": ("了", "着", "过"),
    "sfp": ("吧", "嘛", "啊", "呢", "呗", "呀", "咯"),
    "degree": ("很", "太", "挺", "超级", "贼", "有点"),
}

EPISTEMIC_BOOSTERS = ("肯定", "一定", "绝对", "必须", "明显", "毫无疑问", "确实")
EPISTEMIC_HEDGES = ("可能", "大概", "也许", "好像", "应该", "不一定", "感觉")
DEONTIC_MARKERS = ("应该", "必须", "得", "别", "不要", "最好")
REASON_MARKERS = ("为了", "打算", "想要", "决定", "图")
CAUSE_MARKERS = ("因为", "导致", "害得", "被逼", "没办法")

COORD_MARKERS: dict[str, re.Pattern[str]] = {
    "tilde": re.compile(r"[~～]"),
    "ellipsis": re.compile(r"(\.{2,}|…+|。{2,})"),
    "question": re.compile(r"[?？]"),
    "laughter": re.compile(r"(哈{2,}|笑死|hh+)", re.IGNORECASE),
    "hedge": re.compile(r"(可能|大概|好像|应该|感觉)"),
    "sfp": re.compile(r"[吧嘛啊呢呗呀咯]$"),
}


def _percentile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = int(round((len(sorted_vals) - 1) * q))
    return float(sorted_vals[max(0, min(idx, len(sorted_vals) - 1))])


def _extract_boundary_ngrams(text: str) -> set[str]:
    clean = WECHAT_EMOJI_RE.sub("", text).strip()
    if not clean:
        return set()
    padded = f"^{clean}$"
    out: set[str] = set()
    for n in (2, 3):
        for i in range(max(0, len(padded) - n + 1)):
            gram = padded[i : i + n]
            if gram[0] in "^$" or gram[-1] in "^$" or any(c in PUNCT_CHARS for c in gram):
                out.add(gram)
    return out


def _compute_f1(target_texts: list[str], partner_texts: list[str]) -> dict[str, Any]:
    t_counter: Counter[str] = Counter()
    p_counter: Counter[str] = Counter()
    for t in target_texts:
        t_counter.update(_extract_boundary_ngrams(t))
    for t in partner_texts:
        p_counter.update(_extract_boundary_ngrams(t))
    n_t, n_p = len(target_texts) or 1, len(partner_texts) or 1
    k_sigs: list[dict[str, Any]] = []
    for g, c in t_counter.most_common(60):
        t_rate, p_rate = c / n_t, p_counter[g] / n_p
        if c >= 2 and t_rate >= 0.02 and (p_rate == 0.0 or t_rate >= 3.0 * p_rate):
            k_sigs.append({"gram": g, "target_rate": round(t_rate, 3), "partner_rate": round(p_rate, 3), "count": c})
            if len(k_sigs) >= 12:
                break
    return {
        "top_boundary_ngrams": [{"gram": g, "count": c} for g, c in t_counter.most_common(15)],
        "k_signatures": k_sigs,
    }


def _compute_f3_turns(target_msgs: list[dict[str, Any]], gap_seconds: float = 90.0) -> dict[str, Any]:
    if not target_msgs:
        return {"turn_count": 0, "avg_bubbles_per_turn": 0.0, "multi_bubble_ratio": 0.0}
    turns, curr = [], 1
    for prev, nxt in zip(target_msgs, target_msgs[1:]):
        if nxt["ts"] - prev["ts"] <= gap_seconds:
            curr += 1
        else:
            turns.append(curr)
            curr = 1
    turns.append(curr)
    return {
        "turn_count": len(turns),
        "avg_bubbles_per_turn": round(sum(turns) / len(turns), 2),
        "multi_bubble_ratio": round(sum(1 for x in turns if x >= 2) / len(turns), 3),
    }


def _compute_f4_minimal(texts: list[str]) -> dict[str, Any]:
    en_single = sum(1 for t in texts if t.strip() == "嗯")
    en_redup = sum(1 for t in texts if re.fullmatch(r"嗯{2,}", t.strip()))
    hehe_count = sum(1 for t in texts if "呵呵" in t)
    haha_bins = {"len_2": 0, "len_3": 0, "len_4_plus": 0}
    emoji_counter: Counter[str] = Counter()
    for t in texts:
        emoji_counter.update(WECHAT_EMOJI_RE.findall(t))
        for m in HAHA_RUN_RE.finditer(t):
            ln = len(m.group(0))
            haha_bins["len_2" if ln == 2 else ("len_3" if ln == 3 else "len_4_plus")] += 1
    micro_counter = Counter(t for t in texts if len(t) <= 6)
    return {
        "en_single_count": en_single,
        "en_reduplicated_count": en_redup,
        "hehe_count": hehe_count,
        "haha_length_bins": haha_bins,
        "top_micro_reactions": [{"text": k, "count": v} for k, v in micro_counter.most_common(15)],
        "top_wechat_emojis": [{"emoji": k, "count": v} for k, v in emoji_counter.most_common(12)],
    }


def _compute_f5_latency(messages: list[dict[str, Any]], target_sender: str) -> dict[str, Any]:
    dts: list[float] = []
    for prev, curr in zip(messages, messages[1:]):
        if prev["msg_type"] == "text" and curr["msg_type"] == "text":
            if prev["sender"] != target_sender and curr["sender"] == target_sender:
                dt = curr["ts"] - prev["ts"]
                if 0 <= dt <= 86400:
                    dts.append(dt)
    if not dts:
        return {"reply_count": 0, "log_latency_median": 0.0, "log_latency_iqr": 0.0, "silence_10x_violation_rate": 0.0}
    dts.sort()
    logs = sorted(math.log(d + 1.0) for d in dts)
    med_dt = max(_percentile(dts, 0.50), 1.0)
    violations = sum(1 for d in dts if d > 10.0 * med_dt)
    return {
        "reply_count": len(dts),
        "log_latency_median": round(_percentile(logs, 0.50), 3),
        "log_latency_iqr": round(_percentile(logs, 0.75) - _percentile(logs, 0.25), 3),
        "silence_10x_violation_rate": round(violations / len(dts), 3),
    }


def _compute_f6_mattr(texts: list[str], window: int = 100) -> dict[str, Any]:
    chars = re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", "".join(texts))
    if not chars:
        mattr = 0.0
    elif len(chars) <= window:
        mattr = len(set(chars)) / len(chars)
    else:
        ratios = [len(set(chars[i : i + window])) / window for i in range(0, len(chars) - window + 1, 10)]
        mattr = sum(ratios) / len(ratios)
    total = len(texts) or 1
    fw_rates = {cls: round(sum(1 for t in texts if any(w in t for w in words)) / total, 3) for cls, words in FUNCTION_WORD_CLASSES.items()}
    return {"mattr": round(mattr, 3), "function_word_rates": fw_rates}


def _compute_f7_coordination(messages: list[dict[str, Any]], target_sender: str) -> dict[str, float]:
    pairs = [
        (p["text"], c["text"])
        for p, c in zip(messages, messages[1:])
        if p["msg_type"] == "text" and c["msg_type"] == "text"
        and p["sender"] != target_sender and c["sender"] == target_sender and (c["ts"] - p["ts"]) <= 3600
    ]
    if not pairs:
        return {k: 0.0 for k in COORD_MARKERS}
    scores: dict[str, float] = {}
    n_all = len(pairs)
    for name, rx in COORD_MARKERS.items():
        p_t = sum(1 for _, t in pairs if rx.search(t)) / n_all
        cond = [(p, t) for p, t in pairs if rx.search(p)]
        scores[name] = round(sum(1 for _, t in cond if rx.search(t)) / len(cond) - p_t, 3) if cond else 0.0
    return scores


def _compute_f12_decay(target_msgs: list[dict[str, Any]], latest_ts: float) -> dict[str, Any]:
    monthly = Counter(datetime.fromtimestamp(m["ts"]).strftime("%Y-%m") for m in target_msgs)
    neff: dict[str, float] = {}
    for hl in (90, 180, 365):
        lam = math.log(2.0) / hl
        ws = [math.exp(-lam * max(0.0, (latest_ts - m["ts"]) / 86400.0)) for m in target_msgs]
        w_sum, w_sq = sum(ws), sum(w * w for w in ws)
        neff[f"kish_neff_{hl}d"] = round((w_sum * w_sum) / w_sq, 1) if w_sq > 0 else 0.0
    return {"active_months": len(monthly), "monthly_counts": dict(sorted(monthly.items())), **neff}


def _summarize_slice(msgs: list[dict[str, Any]], partner_texts: list[str]) -> dict[str, Any]:
    text_msgs = [m for m in msgs if m["msg_type"] == "text"]
    texts = [m["text"] for m in text_msgs]
    lengths = sorted(float(len(t)) for t in texts)
    total = len(texts) or 1
    short_t, long_t = [t for t in texts if len(t) <= 5], [t for t in texts if len(t) > 15]
    short_p = sum(1 for t in short_t if t.endswith("。") and not t.endswith("。。")) / (len(short_t) or 1)
    long_p = sum(1 for t in long_t if t.endswith("。") and not t.endswith("。。")) / (len(long_t) or 1)
    f2 = {
        "short_trailing_period_rate": round(short_p, 3),
        "long_trailing_period_rate": round(long_p, 3),
        "delta_period": round(short_p - long_p, 3),
        "pure_ellipsis_ratio": round(sum(1 for t in texts if is_pure_ellipsis(t)) / total, 3),
        "multi_q_excl_ratio": round(sum(1 for t in texts if MULTI_Q_EXCL_RE.search(t)) / total, 3),
        "tilde_ratio": round(sum(1 for t in texts if "~" in t or "～" in t) / total, 3),
        "elongation_ratio": round(sum(1 for t in texts if ELONGATION_RE.search(t)) / total, 3),
        "no_trailing_punct_ratio": round(sum(1 for t in texts if t[-1] not in PUNCT_CHARS) / total, 3),
    }
    return {
        "text_message_count": len(texts),
        "char_len_median": _percentile(lengths, 0.50),
        "char_len_p75": _percentile(lengths, 0.75),
        "char_len_p90": _percentile(lengths, 0.90),
        "f1_boundary_and_ksigs": _compute_f1(texts, partner_texts),
        "f2_punctuation_pragmatics": f2,
        "f3_turn_bursting_90s": _compute_f3_turns(text_msgs, gap_seconds=90.0),
        "f4_minimal_responses": _compute_f4_minimal(texts),
        "f6_function_words_mattr": _compute_f6_mattr(texts),
        "f10_epistemic_attribution": {
            "booster_rate": round(sum(1 for t in texts if any(w in t for w in EPISTEMIC_BOOSTERS)) / total, 3),
            "hedge_rate": round(sum(1 for t in texts if any(w in t for w in EPISTEMIC_HEDGES)) / total, 3),
            "deontic_rate": round(sum(1 for t in texts if any(w in t for w in DEONTIC_MARKERS)) / total, 3),
            "reason_to_cause_ratio": round(
                sum(1 for t in texts if any(w in t for w in REASON_MARKERS))
                / max(sum(1 for t in texts if any(w in t for w in CAUSE_MARKERS)), 1), 2,
            ),
        },
    }


def compute_stylometry(messages: list[dict[str, Any]], target_sender: str, recent_window_days: int = 365) -> dict[str, Any]:
    """Build deterministic F1-F12 linguistic fingerprint + longitudinal drift report."""
    target_msgs = [m for m in messages if m["sender"] == target_sender]
    if not target_msgs:
        return {"target_sender": target_sender, "error": "No messages found for target_sender"}
    partner_texts = [m["text"] for m in messages if m["sender"] != target_sender and m["msg_type"] == "text"]
    latest_ts = max(m["ts"] for m in messages)
    cutoff_365, cutoff_180 = latest_ts - recent_window_days * 86400, latest_ts - 180 * 86400
    return {
        "target_sender": target_sender,
        "total_corpus_messages": len(messages),
        "target_total_messages": len(target_msgs),
        "recent_window_days": recent_window_days,
        "f5_latency_and_silence": _compute_f5_latency(messages, target_sender),
        "f7_directional_coordination": _compute_f7_coordination(messages, target_sender),
        "f12_temporal_drift_and_decay": _compute_f12_decay(target_msgs, latest_ts),
        "overall": _summarize_slice(target_msgs, partner_texts),
        "recent_180d": _summarize_slice([m for m in target_msgs if m["ts"] >= cutoff_180], partner_texts),
        "recent": _summarize_slice([m for m in target_msgs if m["ts"] >= cutoff_365], partner_texts),
        "early": _summarize_slice([m for m in target_msgs if m["ts"] < cutoff_365], partner_texts),
    }


def render_stylometry_brief(report: dict[str, Any]) -> str:
    """Render a compact ~400-600 token Markdown brief for Pass 1 and Pass 3."""
    if "error" in report:
        return f"# Stylometry Brief\n\nError: {report['error']}\n"
    f5, f7, f12 = report["f5_latency_and_silence"], report["f7_directional_coordination"], report["f12_temporal_drift_and_decay"]
    slices = [("overall", "全量"), ("recent_180d", "近180天"), ("recent", f"近{report.get('recent_window_days', 365)}天"), ("early", "早期")]
    lines = [
        f"# Stylometry Brief ({report['target_sender']})",
        f"- 语料规模：总计 {report['total_corpus_messages']} 条，目标发言 {report['target_total_messages']} 条，活跃 {f12['active_months']} 个月；Kish N_eff(90d/180d/365d) = {f12['kish_neff_90d']} / {f12['kish_neff_180d']} / {f12['kish_neff_365d']}",
        f"- F5 回复延迟：有效回复 {f5['reply_count']} 次，log延迟中位={f5['log_latency_median']} (IQR={f5['log_latency_iqr']})，10x沉默违背率={f5['silence_10x_violation_rate']}",
        f"- F7 有向协调 C^m(partner→target)：" + "，".join(f"{k}={v:+.3f}" for k, v in f7.items()),
        "",
        "| 切片 | 文本数 | 长度(中位/P75/P90) | Δ_period(短/长) | 纯省略号 | 无尾标点 | 波浪号 | 90s连发率(均气泡) | MATTR | 强化/缓和/理由比 |",
        "| :--- | ---: | :--- | :--- | ---: | ---: | ---: | :--- | ---: | :--- |",
    ]
    for key, label in slices:
        s = report.get(key, {})
        f2, f3, f6, f10 = s["f2_punctuation_pragmatics"], s["f3_turn_bursting_90s"], s["f6_function_words_mattr"], s["f10_epistemic_attribution"]
        lines.append(
            f"| {label} | {s['text_message_count']} | {s['char_len_median']:.0f}/{s['char_len_p75']:.0f}/{s['char_len_p90']:.0f} "
            f"| {f2['delta_period']:+.3f}({f2['short_trailing_period_rate']:.2f}/{f2['long_trailing_period_rate']:.2f}) "
            f"| {f2['pure_ellipsis_ratio']:.3f} | {f2['no_trailing_punct_ratio']:.3f} | {f2['tilde_ratio']:.3f} "
            f"| {f3['multi_bubble_ratio']:.3f}({f3['avg_bubbles_per_turn']:.2f}) | {f6['mattr']:.3f} "
            f"| {f10['booster_rate']:.2f}/{f10['hedge_rate']:.2f}/{f10['reason_to_cause_ratio']:.2f} |"
        )
    ref_slice = report["recent_180d"] if report["recent_180d"]["text_message_count"] >= 20 else report["overall"]
    f4 = ref_slice["f4_minimal_responses"]
    top_micro = "、".join(f"`{x['text']}`({x['count']})" for x in f4["top_micro_reactions"][:8])
    top_emojis = "、".join(f"`{x['emoji']}`({x['count']})" for x in f4.get("top_wechat_emojis", [])[:8]) or "无"
    ksigs = "、".join(f"`{x['gram']}`({x['target_rate']:.2f})" for x in ref_slice["f1_boundary_and_ksigs"]["k_signatures"][:8]) or "无"
    lines += [
        "",
        f"- F4 微回应（近180天优先）：单字`嗯`={f4['en_single_count']}，叠词`嗯嗯+`={f4['en_reduplicated_count']}，`呵呵`={f4['hehe_count']}，`哈哈`分档(2/3/4+)={f4['haha_length_bins']['len_2']}/{f4['haha_length_bins']['len_3']}/{f4['haha_length_bins']['len_4_plus']}",
        f"- 高频短回应 Top8：{top_micro}",
        f"- 高频微信表情 Top8：{top_emojis}",
        f"- F1 相对专属边界指纹 k_signatures（≥3×对方）：{ksigs}",
    ]
    return "\n".join(lines) + "\n"
