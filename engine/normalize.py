"""Stage 0: Normalize chat exports and apply hard-PII-only redaction.

Public API:
- is_pure_ellipsis(text: str) -> bool
- load_raw_messages(path: Path) -> list[dict]
- redact_hard_pii(text: str) -> str
- normalize_messages(raw: list[dict], config: dict) -> list[dict]

Design invariants (Contract 3 & Track 01 F2):
- Real names, nicknames, shared acquaintances, WeChat inline emojis ([愉快]), and slang are
  preserved by default. Only hard credentials/PII (phone, ID/bank cards, API tokens, passwords/OTP)
  are redacted (applied to both text and quote).
- Pure-ellipsis turns ('...', '……', '。。') are preserved as msg_type == 'text'.
"""

from __future__ import annotations

import csv
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

# Long digit runs are identifiers, not credentials, when they live inside a link or a DOI
# suffix (e.g. https://example.com/order/1234567890123456789, 10.1177/019394598801000204).
# Card numbers are therefore matched separately from the patterns below, so those spans can be skipped.
CARD_NUM_RE = re.compile(r"(?<!\d)\d{16,19}(?!\d)")
PROTECTED_SPAN_RE = re.compile(r"https?://\S+|www\.\S+|(?<![\d.])10\.\d{4,9}/\S+", re.IGNORECASE)

HARD_PII_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "[PHONE]"),
    (re.compile(r"(?<!\d)[1-9]\d{5}(19|20)\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])\d{3}[\dXx](?!\d)"), "[ID_CARD]"),
    (
        re.compile(r"(?<![A-Za-z0-9_])(sk-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{20,})(?![A-Za-z0-9_])"),
        "[API_KEY]",
    ),
    (re.compile(r"(验证码|密码|password|passwd|otp)\s*[:：是为]?\s*[A-Za-z0-9!@#$%^&*_-]{4,24}", re.IGNORECASE), r"\1:[SECRET]"),
]

MEDIA_PLACEHOLDER_RE = re.compile(
    r"^(\[(图片|表情|语音|视频|文件|动画表情|位置|转账|红包|通话|系统消息)\]|<msg>.*</msg>|https?://\S+)$",
    re.IGNORECASE,
)

PURE_ELLIPSIS_RE = re.compile(r"^(\.{2,}|…+|。{2,})$")


def is_pure_ellipsis(text: str) -> bool:
    """Return True if text is a standalone ellipsis turn ('...', '……', '。。')."""
    return bool(PURE_ELLIPSIS_RE.match(text.strip()))


def _redact_card_numbers(text: str) -> str:
    """Mask 16-19 digit runs that are not part of a URL or DOI suffix."""
    if not CARD_NUM_RE.search(text):
        return text
    protected = [m.span() for m in PROTECTED_SPAN_RE.finditer(text)]

    def _mask(match: re.Match[str]) -> str:
        start = match.start()
        if any(low <= start < high for low, high in protected):
            return match.group(0)
        return "[CARD_NUM]"

    return CARD_NUM_RE.sub(_mask, text)


def redact_hard_pii(text: str) -> str:
    """Redact hard credentials/PII while preserving personal names and nicknames."""
    result = text
    for pattern, repl in HARD_PII_PATTERNS:
        result = pattern.sub(repl, result)
    return _redact_card_numbers(result)


def _parse_timestamp(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value / 1000.0 if value > 1e12 else value)
    text = str(value).strip()
    if text.isdigit():
        num = float(text)
        return num / 1000.0 if num > 1e12 else num
    for fmt in (
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%Y/%m/%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
    ):
        try:
            return datetime.strptime(text, fmt).timestamp()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _extract_text(raw_text: Any) -> str:
    if isinstance(raw_text, str):
        return raw_text.strip()
    if isinstance(raw_text, list):
        parts = [p if isinstance(p, str) else str(p.get("text", "")) for p in raw_text]
        return "".join(parts).strip()
    return "" if raw_text is None else str(raw_text).strip()


def _normalize_quote(raw_quote: Any, enable_pii: bool) -> Any:
    if raw_quote is None:
        return None
    if isinstance(raw_quote, str):
        q = raw_quote.strip()
        if not q:
            return None
        return redact_hard_pii(q) if enable_pii else q
    if isinstance(raw_quote, dict):
        cleaned: dict[str, Any] = {}
        for k, v in raw_quote.items():
            if isinstance(v, str):
                s = v.strip()
                if s:
                    cleaned[k] = redact_hard_pii(s) if (enable_pii and k in ("text", "content")) else s
            elif v is not None:
                cleaned[k] = v
        return cleaned or None
    return None


def load_raw_messages(path: Path) -> list[dict[str, Any]]:
    """Load chat records from .json, .jsonl, or .csv exports."""
    suffix = path.suffix.lower()
    if suffix == ".jsonl":
        with path.open("r", encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    if suffix == ".json":
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and isinstance(data.get("messages"), list):
            return data["messages"]
        if isinstance(data, list):
            return data
        raise ValueError(f"Unsupported JSON structure in {path}")
    if suffix == ".csv":
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))
    raise ValueError(f"Unsupported chat export format: {suffix}")


def _in_excluded_dates(ts: float, ranges: list[str]) -> bool:
    if not ranges:
        return False
    day = datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
    for item in ranges:
        if ".." in item:
            start, end = [s.strip() for s in item.split("..", 1)]
            if start <= day <= end:
                return True
        elif day == item.strip():
            return True
    return False


def normalize_messages(raw: list[dict[str, Any]], config: dict[str, Any]) -> list[dict[str, Any]]:
    """Normalize heterogeneous chat records into sorted standard dicts."""
    enable_pii = bool(config.get("enable_hard_pii_redaction", True))
    exclude_kw = [str(k) for k in config.get("exclude_keywords", []) if str(k).strip()]
    exclude_dates = [str(r) for r in config.get("exclude_date_ranges", []) if str(r).strip()]

    target_sender = str(config.get("target_sender") or "").strip()
    partner_sender = str(config.get("partner_sender") or config.get("friend_sender") or "").strip()
    allowed_senders = {target_sender, partner_sender} if (target_sender and partner_sender) else None

    normalized: list[dict[str, Any]] = []
    for row in raw:
        ts = _parse_timestamp(
            row.get("ts")
            or row.get("timestamp")
            or row.get("time")
            or row.get("date_unixtime")
            or row.get("create_time")
            or row.get("date")
        )
        sender = str(row.get("sender") or row.get("from") or row.get("talker") or row.get("author") or "").strip()
        text = _extract_text(row.get("text") if "text" in row else row.get("content") or row.get("message"))
        if ts is None or not sender or not text:
            continue
        if allowed_senders is not None and sender not in allowed_senders:
            continue
        if _in_excluded_dates(ts, exclude_dates):
            continue
        if any(kw in text for kw in exclude_kw):
            continue

        msg_type = "text" if is_pure_ellipsis(text) else ("media_or_link" if MEDIA_PLACEHOLDER_RE.match(text) else "text")
        clean_text = redact_hard_pii(text) if (enable_pii and msg_type == "text") else text
        record: dict[str, Any] = {
            "ts": ts,
            "iso_time": datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S"),
            "sender": sender,
            "text": clean_text,
            "msg_type": msg_type,
        }
        quote = _normalize_quote(row.get("quote"), enable_pii)
        if quote is not None:
            record["quote"] = quote
        normalized.append(record)

    normalized.sort(key=lambda m: m["ts"])
    return normalized
