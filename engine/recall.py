"""Runtime anchor retriever (zero dependencies; also shipped inside compiled Skills).

Public API:
- recall_episodes(episodes_path: Path, scene: str | None, query: str, top_k: int, allow_quarantine: bool) -> list[dict]
- format_anchor(episodes: list[dict], max_chars: int = 240) -> str

Design invariants:
- Fail-closed: when allow_quarantine=False, ONLY records with pool == 'normal_agentic' are allowed
  (records missing 'pool' or in 'quarantine_negative' are strictly rejected).
- Tokenization uses Chinese bigrams + alphanumeric tokens (no noisy Chinese unigrams).
- Anchor formatting truncates strictly at complete dialogue turn boundaries.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


def _tokenize(text: str) -> set[str]:
    words = set(re.findall(r"[A-Za-z0-9_]+", text.lower()))
    cn_chars = re.findall(r"[\u4e00-\u9fff]", text)
    bigrams = {"".join(cn_chars[i : i + 2]) for i in range(max(0, len(cn_chars) - 1))}
    return words | bigrams


def recall_episodes(
    episodes_path: Path,
    scene: str | None = None,
    query: str = "",
    top_k: int = 4,
    allow_quarantine: bool = False,
) -> list[dict[str, Any]]:
    """Retrieve top-k real dialogue anchors matching scene and query."""
    if not episodes_path.exists():
        return []
    episodes: list[dict[str, Any]] = []
    with episodes_path.open("r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            item = json.loads(line)
            if not allow_quarantine and item.get("pool") != "normal_agentic":
                continue
            episodes.append(item)

    query_tokens = _tokenize(query)
    scored: list[tuple[float, dict[str, Any]]] = []
    for ep in episodes:
        score = 0.0
        if scene and ep.get("scene") == scene:
            score += 5.0
        if ep.get("era") == "recent":
            score += 1.0
        if query_tokens:
            blob = " ".join(
                [str(ep.get("summary", "")), " ".join(str(m.get("text", "")) for m in ep.get("dialogue", []))]
            )
            score += len(query_tokens & _tokenize(blob)) * 1.5
        scored.append((score, ep))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [ep for _, ep in scored[:top_k]]


def format_anchor(episodes: list[dict[str, Any]], max_chars: int = 240) -> str:
    """Format recalled episodes into a compact ~110-token anchor, truncating only at full turn boundaries."""
    if not episodes:
        return "[VOICE_ANCHOR: empty]"
    lines: list[str] = ["[VOICE_ANCHOR]"]
    used = len(lines[0])
    for ep in episodes:
        scene = ep.get("scene", "general")
        header = f"({scene})"
        turns = [
            f"{m.get('sender', '?')}: {(str(m.get('text', '')).strip()[:47] + '…') if len(str(m.get('text', '')).strip()) > 48 else str(m.get('text', '')).strip()}"
            for m in ep.get("dialogue", [])[:3]
        ]
        built: list[str] = []
        for turn in turns:
            candidate_turns = built + [turn]
            candidate_entry = f"{header} {' / '.join(candidate_turns)}".strip()
            if used + len(candidate_entry) + 1 <= max_chars:
                built = candidate_turns
            else:
                break
        if not built:
            break
        entry = f"{header} {' / '.join(built)}".strip()
        lines.append(entry)
        used += len(entry) + 1
    return "\n".join(lines) if len(lines) > 1 else "[VOICE_ANCHOR: empty]"


def main() -> None:
    parser = argparse.ArgumentParser(description="Recall real dialogue anchors for runtime style calibration.")
    parser.add_argument("--episodes", type=Path, default=Path(__file__).resolve().parent.parent / "references" / "episodes.jsonl")
    parser.add_argument("--scene", type=str, default=None)
    parser.add_argument("--query", type=str, default="")
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--allow-quarantine", action="store_true")
    parser.add_argument("--format", choices=("json", "anchor"), default="json")
    parser.add_argument("--max-chars", type=int, default=240)
    args = parser.parse_args()

    hits = recall_episodes(args.episodes, args.scene, args.query, args.top_k, args.allow_quarantine)
    if args.format == "anchor":
        print(format_anchor(hits, max_chars=args.max_chars))
    else:
        print(json.dumps(hits, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
