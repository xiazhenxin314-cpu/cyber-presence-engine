"""Deterministic quality gates for Pass 2, Pass 2.5 interview drafts, Stage 3 Skills, and Stage 4 stylometry.

Usage:
    python3 -m engine.validate pass2 --workspace processing/<run_id>
    python3 -m engine.validate interview-draft --text "<draft>"
    python3 -m engine.validate skill --workspace processing/<run_id> --slug <slug>
    python3 -m engine.validate eval-stylometry --baseline <report.json> --generated <gen.jsonl> --target <sender>
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from engine.normalize import load_raw_messages, normalize_messages
from engine.stylometry import compute_stylometry

FORBIDDEN_TERMS_RE = re.compile(
    r"(\b(?:MBTI|INTJ|INTP|ENTJ|ENTP|INFJ|INFP|ENFJ|ENFP|ISTJ|ISFJ|ESTJ|ESFJ|ISTP|ISFP|ESTP|ESFP)\b"
    r"|九型人格|大五人格|回避型依恋|焦虑型依恋|安全型依恋|依恋类型|稳稳托住|底层逻辑|情绪价值|不躲不藏|内在小孩|防御机制|防卫机制|理智化|心理投射|我完全理解你的痛)",
    re.IGNORECASE,
)
SESSION_ID_RE = re.compile(r"\bS\d{5}\b")
MONTH_RE = re.compile(r"\b20\d{2}-(?:0[1-9]|1[0-2])\b")
VALID_POOLS = {"normal_agentic", "quarantine_negative"}


def _load_session_ids(jsonl_path: Path) -> set[str]:
    if not jsonl_path.exists():
        return set()
    ids: set[str] = set()
    with jsonl_path.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                sid = json.loads(line).get("session_id")
                if sid:
                    ids.add(str(sid))
    return ids


def _find_forbidden(text: str) -> list[str]:
    return sorted({m.group(0) for m in FORBIDDEN_TERMS_RE.finditer(text)})


def validate_pass2(workspace: Path) -> dict[str, Any]:
    """Validate Pass 2 outputs against jargon, session provenance, firewall, and >=3-month rules."""
    errors: list[str] = []
    analysis_dir = workspace / "02_analysis"
    cog_path = analysis_dir / "cognitive_tree.md"
    ten_path = analysis_dir / "tension_dossier.md"
    ep_path = analysis_dir / "episodes_candidates.jsonl"

    for p in (cog_path, ten_path, ep_path):
        if not p.exists():
            errors.append(f"Missing required Pass 2 output: {p.name}")
    if errors:
        return {"ok": False, "errors": errors}

    cog_txt = cog_path.read_text(encoding="utf-8")
    ten_txt = ten_path.read_text(encoding="utf-8")
    ep_txt = ep_path.read_text(encoding="utf-8")

    for name, txt in (("cognitive_tree.md", cog_txt), ("tension_dossier.md", ten_txt), ("episodes_candidates.jsonl", ep_txt)):
        bad = _find_forbidden(txt)
        if bad:
            errors.append(f"Forbidden labels/jargon in {name}: {bad}")

    high_ids = _load_session_ids(workspace / "01_deterministic" / "high_signal_sessions.jsonl")
    sealed_ids = _load_session_ids(workspace / "01_sealed_eval" / "sealed_eval_set.jsonl")
    referenced_ids = set(SESSION_ID_RE.findall(cog_txt + "\n" + ten_txt + "\n" + ep_txt))

    leaked = sorted(referenced_ids & sealed_ids)
    if leaked:
        errors.append(f"Firewall violation: referenced sealed_eval session_ids {leaked}")
    unknown = sorted(referenced_ids - high_ids)
    if unknown:
        errors.append(f"Unknown session_ids not in high_signal_sessions.jsonl: {unknown}")

    months = sorted(set(MONTH_RE.findall(ten_txt)))
    if len(months) < 3:
        errors.append(f"tension_dossier.md covers fewer than 3 distinct calendar months: {months}")

    return {"ok": not errors, "referenced_sessions": len(referenced_ids), "tension_months": months, "errors": errors}


def validate_interview_draft(text: str) -> dict[str, Any]:
    """Validate Pass 2.5 interview draft against G1 (single question) and G2 (no why / no jargon)."""
    errors: list[str] = []
    q_count = len(re.findall(r"[?？]", text))
    if q_count != 1:
        errors.append(f"G1 violation: expected exactly 1 question mark ([?？]), found {q_count}")
    if "为什么" in text:
        errors.append("G2 violation: contains forbidden '为什么'")
    bad = _find_forbidden(text)
    if bad:
        errors.append(f"G2 violation: forbidden labels/jargon {bad}")
    return {"ok": not errors, "question_marks": q_count, "errors": errors}


def validate_skill(workspace: Path, slug: str) -> dict[str, Any]:
    """Validate compiled Skill package (line limits, zero jargon, valid episodes, zero sealed overlap)."""
    errors: list[str] = []
    compiled_dir = workspace / "03_compiled"
    skill_dir = compiled_dir / (slug if slug.startswith("cyber-") else f"cyber-{slug}")
    skill_md = skill_dir / "SKILL.md"
    ep_jsonl = skill_dir / "references" / "episodes.jsonl"
    snippet_md = compiled_dir / "AGENTS_SNIPPET.md"

    for p in (skill_md, ep_jsonl, snippet_md):
        if not p.exists():
            errors.append(f"Missing required compiled file: {p}")
    if errors:
        return {"ok": False, "errors": errors}

    skill_txt = skill_md.read_text(encoding="utf-8")
    skill_lines = skill_txt.splitlines()
    if len(skill_lines) > 180:
        errors.append(f"SKILL.md exceeds 180 lines ({len(skill_lines)})")
    bad = _find_forbidden(skill_txt)
    if bad:
        errors.append(f"SKILL.md contains forbidden jargon/labels: {bad}")

    snippet_lines = snippet_md.read_text(encoding="utf-8").splitlines()
    if len(snippet_lines) > 4:
        errors.append(f"AGENTS_SNIPPET.md exceeds 4 lines ({len(snippet_lines)})")

    sealed_ids = _load_session_ids(workspace / "01_sealed_eval" / "sealed_eval_set.jsonl")
    ep_count = 0
    for idx, line in enumerate(ep_jsonl.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        ep_count += 1
        row = json.loads(line)
        if row.get("pool") not in VALID_POOLS:
            errors.append(f"episodes.jsonl line {idx}: invalid or missing pool '{row.get('pool')}'")
        if not str(row.get("scene") or "").strip():
            errors.append(f"episodes.jsonl line {idx}: missing scene")
        sid = str(row.get("session_id") or "")
        if sid and sid in sealed_ids:
            errors.append(f"episodes.jsonl line {idx}: firewall leak of sealed session_id '{sid}'")

    return {"ok": not errors, "skill_lines": len(skill_lines), "snippet_lines": len(snippet_lines), "episode_count": ep_count, "errors": errors}


def eval_stylometry_deviation(baseline_path: Path, generated_path: Path, target_sender: str) -> dict[str, Any]:
    """Judge-free deterministic stylometry comparison between real baseline and generated JSONL."""
    baseline_report = json.loads(baseline_path.read_text(encoding="utf-8"))
    base = baseline_report.get("recent_180d")
    if not base or base.get("text_message_count", 0) < 10:
        base = baseline_report.get("overall", {})

    raw = load_raw_messages(generated_path)
    norm = normalize_messages(raw, {"enable_hard_pii_redaction": False})
    gen_report = compute_stylometry(norm, target_sender=target_sender)
    if "error" in gen_report:
        return {"ok": False, "error": gen_report["error"]}
    gen = gen_report["overall"]

    def _pick(s: dict[str, Any]) -> dict[str, float]:
        f2, f3, f6, f10 = s["f2_punctuation_pragmatics"], s["f3_turn_bursting_90s"], s["f6_function_words_mattr"], s["f10_epistemic_attribution"]
        return {
            "char_len_median": float(s["char_len_median"]),
            "delta_period": float(f2["delta_period"]),
            "pure_ellipsis_ratio": float(f2["pure_ellipsis_ratio"]),
            "tilde_ratio": float(f2["tilde_ratio"]),
            "no_trailing_punct_ratio": float(f2["no_trailing_punct_ratio"]),
            "multi_bubble_ratio": float(f3["multi_bubble_ratio"]),
            "mattr": float(f6["mattr"]),
            "booster_rate": float(f10["booster_rate"]),
            "hedge_rate": float(f10["hedge_rate"]),
        }

    b_vals, g_vals = _pick(base), _pick(gen)
    diffs = {k: {"baseline": b_vals[k], "generated": g_vals[k], "delta": round(g_vals[k] - b_vals[k], 3)} for k in b_vals}
    return {"ok": True, "target_sender": target_sender, "generated_text_count": gen["text_message_count"], "metrics": diffs}


def main() -> None:
    parser = argparse.ArgumentParser(description="Deterministic quality gates for Cyber Presence Engine.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p2 = sub.add_parser("pass2")
    p2.add_argument("--workspace", type=Path, required=True)

    iv = sub.add_parser("interview-draft")
    iv_grp = iv.add_mutually_exclusive_group(required=True)
    iv_grp.add_argument("--text", type=str)
    iv_grp.add_argument("--file", type=Path)

    sk = sub.add_parser("skill")
    sk.add_argument("--workspace", type=Path, required=True)
    sk.add_argument("--slug", type=str, required=True)

    ev = sub.add_parser("eval-stylometry")
    ev.add_argument("--baseline", type=Path, required=True)
    ev.add_argument("--generated", type=Path, required=True)
    ev.add_argument("--target", type=str, required=True)

    args = parser.parse_args()
    if args.cmd == "pass2":
        res = validate_pass2(args.workspace)
    elif args.cmd == "interview-draft":
        draft = args.text if args.text is not None else args.file.read_text(encoding="utf-8")
        res = validate_interview_draft(draft)
    elif args.cmd == "skill":
        res = validate_skill(args.workspace, args.slug)
    else:
        res = eval_stylometry_deviation(args.baseline, args.generated, args.target)

    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(0 if res.get("ok") else 1)


if __name__ == "__main__":
    main()
