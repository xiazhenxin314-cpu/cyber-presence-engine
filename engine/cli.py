"""Unified CLI entrypoint for deterministic Stage 0 + Stage 1 execution and pre-flight probing.

Usage:
    python3 -m engine.cli probe --file path/to/messages.jsonl
    python3 -m engine.cli run --workspace processing/<run_id>
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from engine.normalize import load_raw_messages, normalize_messages
from engine.segment import build_sessions, export_pass1_sample, export_pass2_chunks, partition_sessions
from engine.stylometry import compute_stylometry, render_stylometry_brief


def _parse_scalar(val: str) -> Any:
    val = val.strip()
    if val in ("true", "True"):
        return True
    if val in ("false", "False"):
        return False
    if val == "[]":
        return []
    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
        return val[1:-1]
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        return [_parse_scalar(x) for x in inner.split(",")] if inner else []
    if re.fullmatch(r"-?\d+", val):
        return int(val)
    return val


def load_run_config(path: Path) -> dict[str, Any]:
    """Parse simple key-value run.yaml (or .json) without external PyYAML dependency."""
    if path.suffix.lower() == ".json":
        return json.loads(path.read_text(encoding="utf-8"))
    cfg: dict[str, Any] = {}
    current_list_key: str | None = None
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        if line.lstrip().startswith("- ") and current_list_key is not None:
            cfg[current_list_key].append(_parse_scalar(line.lstrip()[2:]))
            continue
        if ":" in line:
            key, rest = line.split(":", 1)
            key, rest = key.strip(), rest.strip()
            if rest == "":
                cfg[key] = []
                current_list_key = key
            else:
                cfg[key] = _parse_scalar(rest)
                current_list_key = None
    return cfg


def probe_export(path: Path, sample_count: int = 3, max_val_chars: int = 25) -> dict[str, Any]:
    """Schema-only pre-flight probe: inspect keys, senders, and truncated samples without context pollution."""
    raw = load_raw_messages(path)
    keys: set[str] = set()
    senders: Counter[str] = Counter()
    samples: list[dict[str, Any]] = []
    for row in raw:
        keys.update(row.keys())
        s = row.get("sender") or row.get("from") or row.get("talker") or row.get("author") or row.get("role")
        senders[str(s)] += 1
        if len(samples) < sample_count:
            clipped = {
                k: (v[:max_val_chars] + "..." if isinstance(v, str) and len(v) > max_val_chars else type(v).__name__ if isinstance(v, (dict, list)) else v)
                for k, v in row.items()
            }
            samples.append(clipped)
    return {
        "file_bytes": path.stat().st_size,
        "total_records": len(raw),
        "keys": sorted(keys),
        "top_senders": senders.most_common(10),
        "truncated_samples": samples,
    }


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def run_workspace(workspace_dir: Path) -> dict[str, Any]:
    """Execute deterministic Stage 0 + Stage 1 pipeline inside structured processing/<run_id>/."""
    cfg_path = workspace_dir / "run.yaml"
    if not cfg_path.exists():
        raise FileNotFoundError(f"Missing run config: {cfg_path}")
    config = load_run_config(cfg_path)

    export_path = Path(config["chat_export_path"])
    if not export_path.is_absolute() and not export_path.exists():
        export_path = workspace_dir.parent.parent / export_path

    target_sender = str(config["target_sender"])
    raw = load_raw_messages(export_path)
    normalized = normalize_messages(raw, config)
    stylometry = compute_stylometry(
        normalized,
        target_sender=target_sender,
        recent_window_days=int(config.get("recent_window_days", 365)),
    )
    stylometry_brief = render_stylometry_brief(stylometry)
    sessions = build_sessions(normalized, gap_minutes=int(config.get("session_gap_minutes", 45)))
    high_signal, sealed_eval = partition_sessions(sessions, config)

    high_ids = {s["session_id"] for s in high_signal}
    sealed_ids = {s["session_id"] for s in sealed_eval}
    zero_overlap = high_ids.isdisjoint(sealed_ids)
    if not zero_overlap:
        raise RuntimeError("Evaluation firewall violation: high_signal and sealed_eval overlap")

    pass1_sample = export_pass1_sample(high_signal, target_sender=target_sender, count=int(config.get("pass1_sample_count", 30)))
    pass2_chunks, pass2_manifest = export_pass2_chunks(
        high_signal, max_chars_per_chunk=int(config.get("pass2_max_chars_per_chunk", 20000))
    )

    det_dir = workspace_dir / "01_deterministic"
    sealed_dir = workspace_dir / "01_sealed_eval"
    chunks_dir = det_dir / "pass2_chunks"
    for d in (det_dir, sealed_dir, chunks_dir, workspace_dir / "02_analysis" / "pass2_map", workspace_dir / "03_compiled", workspace_dir / "04_eval"):
        d.mkdir(parents=True, exist_ok=True)

    _write_jsonl(det_dir / "normalized_messages.jsonl", normalized)
    (det_dir / "stylometry_report.json").write_text(json.dumps(stylometry, ensure_ascii=False, indent=2), encoding="utf-8")
    (det_dir / "stylometry_brief.md").write_text(stylometry_brief, encoding="utf-8")
    _write_jsonl(det_dir / "high_signal_sessions.jsonl", high_signal)
    (det_dir / "pass1_sample.txt").write_text(pass1_sample, encoding="utf-8")

    for stale in chunks_dir.glob("chunk_*.txt"):
        stale.unlink()
    for fname, content in pass2_chunks:
        (chunks_dir / fname).write_text(content, encoding="utf-8")
    (chunks_dir / "manifest.json").write_text(json.dumps(pass2_manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_jsonl(sealed_dir / "sealed_eval_set.jsonl", sealed_eval)

    return {
        "normalized_count": len(normalized),
        "total_sessions": len(sessions),
        "high_signal_count": len(high_signal),
        "high_signal_early_count": sum(1 for s in high_signal if s.get("era") == "early"),
        "sealed_eval_count": len(sealed_eval),
        "sealed_eval_early_count": sum(1 for s in sealed_eval if s.get("era") == "early"),
        "zero_overlap_verified": zero_overlap,
        "pass1_sample_chars": len(pass1_sample),
        "pass2_chunk_count": len(pass2_chunks),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Cyber Presence Engine deterministic CLI.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    probe_cmd = sub.add_parser("probe", help="Schema-only pre-flight probe without reading full chat text.")
    probe_cmd.add_argument("--file", type=Path, required=True)
    run_cmd = sub.add_parser("run", help="Run Stage 0 + Stage 1 on a processing/<run_id> workspace.")
    run_cmd.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()

    if args.cmd == "probe":
        print(json.dumps(probe_export(args.file), ensure_ascii=False, indent=2))
    elif args.cmd == "run":
        print(json.dumps(run_workspace(args.workspace), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
