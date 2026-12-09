"""Behavioral tests for the v2.1 deterministic Cyber Presence Engine."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from engine.cli import probe_export, run_workspace
from engine.normalize import is_pure_ellipsis, normalize_messages, redact_hard_pii
from engine.recall import _tokenize, format_anchor, recall_episodes
from engine.segment import (
    _score_session,
    build_sessions,
    compute_friction_score,
    export_pass1_sample,
    export_pass2_chunks,
    partition_sessions,
)
from engine.stylometry import compute_stylometry, render_stylometry_brief
from engine.validate import (
    eval_stylometry_deviation,
    validate_interview_draft,
    validate_pass2,
    validate_skill,
)


class TestCyberPresenceEngineV21(unittest.TestCase):
    def test_normalize_time_quote_partner_whitelist_and_pii(self) -> None:
        raw_text = "老陈，我手机号是13812345678，key是sk-abcdefghijklmnop1234，验证码:889922"
        redacted = redact_hard_pii(raw_text)
        self.assertIn("老陈", redacted)
        self.assertIn("[PHONE]", redacted)
        self.assertIn("[API_KEY]", redacted)
        self.assertIn("验证码:[SECRET]", redacted)
        self.assertTrue(is_pure_ellipsis("...") and is_pure_ellipsis("……") and is_pure_ellipsis("。。"))

        normalized = normalize_messages(
            [
                {"time": "2025-10-01 10:00:00", "sender": "Me", "text": "[愉快] 好的", "quote": "手机号13912345678"},
                {"time": "2025-10-01 10:00:10", "sender": "Friend", "text": "...", "quote": {"speaker": "Me", "text": "密码:abcd1234"}},
                {"time": "2025-10-01 10:00:20", "sender": "ThirdParty", "text": "不该混入"},
                {"time": "2025-10-01 10:00:30", "sender": "Me", "text": "[图片]"},
            ],
            {"target_sender": "Me", "partner_sender": "Friend", "enable_hard_pii_redaction": True},
        )
        self.assertEqual(len(normalized), 3)
        self.assertNotIn("ThirdParty", {m["sender"] for m in normalized})
        self.assertEqual(normalized[0]["msg_type"], "text")
        self.assertEqual(normalized[0]["quote"], "手机号[PHONE]")
        self.assertEqual(normalized[1]["msg_type"], "text")
        self.assertEqual(normalized[1]["quote"]["text"], "密码:[SECRET]")
        self.assertEqual(normalized[2]["msg_type"], "media_or_link")

    def test_redact_card_number_skips_urls_and_doi_suffix(self) -> None:
        # A bare 16-19 digit run is still a bank card and must be masked.
        self.assertEqual(redact_hard_pii("卡号6222021234567890123别外传"), "卡号[CARD_NUM]别外传")

        # The same digit shape inside a link or a DOI suffix is an identifier, so it stays intact.
        untouched = [
            "订单 https://example.com/order/1234567890123456789 你看了吗",
            "链接 http://shop.example.cn/item?id=6222021234567890123",
            "参考 DOI: 10.1177/019394598801000204 这篇",
            "另外 10.1080/17482620500478405 也行",
        ]
        for raw in untouched:
            self.assertEqual(redact_hard_pii(raw), raw)

    def test_stylometry_recent_180d_emoji_separation_and_brief(self) -> None:
        base_ts = 1760000000
        msgs = [
            {"ts": base_ts - 400 * 86400, "sender": "Friend", "text": "你觉得呢~", "msg_type": "text"},
            {"ts": base_ts - 400 * 86400 + 10, "sender": "Me", "text": "嗯嗯，我觉得还行~[捂脸]", "msg_type": "text"},
        ]
        for i in range(9):
            msgs.append({"ts": base_ts - 200 * 86400 + i * 100, "sender": "Friend", "text": f"日常聊天第{i}条", "msg_type": "text"})
        msgs.append({"ts": base_ts - 10, "sender": "Friend", "text": "说白了我也行", "msg_type": "text"})
        msgs.extend(
            [
                {"ts": base_ts, "sender": "Me", "text": "[捂脸]行吧。", "msg_type": "text"},
                {"ts": base_ts + 20, "sender": "Me", "text": "说白了这就是糊弄人[捂脸]", "msg_type": "text"},
                {"ts": base_ts + 40, "sender": "Me", "text": "说白了我也懒得管了哈哈哈哈[呲牙]", "msg_type": "text"},
                {"ts": base_ts + 60, "sender": "Me", "text": "说白了肯定得重做[捂脸]", "msg_type": "text"},
                {"ts": base_ts + 80, "sender": "Me", "text": "说白了算了吧", "msg_type": "text"},
                {"ts": base_ts + 120, "sender": "Me", "text": "[捂脸]", "msg_type": "text"},
                {"ts": base_ts + 200, "sender": "Friend", "text": "还在吗？", "msg_type": "text"},
                {"ts": base_ts + 1600, "sender": "Me", "text": "……", "msg_type": "text"},
            ]
        )
        report = compute_stylometry(msgs, target_sender="Me", recent_window_days=365)
        self.assertIn("recent_180d", report)
        self.assertEqual(report["recent_180d"]["text_message_count"], 7)
        top_grams = {x["gram"] for x in report["overall"]["f1_boundary_and_ksigs"]["top_boundary_ngrams"]}
        k_grams = {x["gram"] for x in report["overall"]["f1_boundary_and_ksigs"]["k_signatures"]}
        self.assertIn("^说白", k_grams)
        self.assertFalse(any("[" in g or "]" in g or g == "^$" for g in top_grams | k_grams))
        top_emojis = {x["emoji"]: x["count"] for x in report["overall"]["f4_minimal_responses"]["top_wechat_emojis"]}
        self.assertEqual(top_emojis.get("[捂脸]"), 5)
        self.assertEqual(top_emojis.get("[呲牙]"), 1)
        brief = render_stylometry_brief(report)
        self.assertIn("近180天", brief)
        self.assertIn("高频微信表情 Top8", brief)
        self.assertIn("[捂脸]", brief)

    def test_segment_caps_era_quotas_and_pass1_truncation(self) -> None:
        base_ts = 1760000000
        long_msgs = []
        for i in range(60):
            long_msgs.append({"ts": base_ts + i * 20, "iso_time": "2025-10-01 10:00:00", "sender": "Friend", "text": "建议你赶紧改一下这个长方案吧别拖了", "msg_type": "text"})
            long_msgs.append({"ts": base_ts + i * 20 + 5, "iso_time": "2025-10-01 10:00:05", "sender": "Me", "text": f"道理我都懂，但是你别替我做决定？#{i}", "msg_type": "text", "quote": "原话"})
        long_session = build_sessions(long_msgs, gap_minutes=45)[0]
        fric = compute_friction_score(long_session, "Me")
        self.assertGreater(fric, 20.0)
        expected_cap = round(30 * 1.2 + 600 * 0.08 + 8 * 4.0 + 20.0 * 1.5, 2)
        self.assertEqual(_score_session(long_session, "Me", long_session["end_ts"], fric), expected_cap)

        # Build 30 recent + 15 early sessions; early must retain 25% quota despite decay
        all_sessions = []
        for idx in range(30):
            t = base_ts - idx * 86400
            all_sessions.append(build_sessions([
                {"ts": t, "iso_time": "2025-09-01 10:00:00", "sender": "Friend", "text": "建议你试试新方案吧挺好用的", "msg_type": "text"},
                {"ts": t + 10, "iso_time": "2025-09-01 10:00:10", "sender": "Me", "text": "道理我都懂，但是我不想改", "msg_type": "text"},
            ], gap_minutes=45)[0])
        for idx in range(15):
            t = base_ts - (450 + idx) * 86400
            all_sessions.append(build_sessions([
                {"ts": t, "iso_time": "2024-06-01 10:00:00", "sender": "Friend", "text": "你觉得呢？", "msg_type": "text"},
                {"ts": t + 10, "iso_time": "2024-06-01 10:00:10", "sender": "Me", "text": "其实我觉得一般", "msg_type": "text"},
            ], gap_minutes=45)[0])
        for i, s in enumerate(all_sessions, start=1):
            s["session_id"] = f"S{i:05d}"

        high, sealed = partition_sessions(all_sessions, {"target_sender": "Me", "max_high_signal_sessions": 20, "sealed_eval_count": 8, "recent_window_days": 365})
        self.assertTrue({s["session_id"] for s in high}.isdisjoint({s["session_id"] for s in sealed}))
        self.assertEqual(sum(1 for s in high if s["era"] == "early"), 5)
        self.assertEqual(sum(1 for s in sealed if s["era"] == "early"), 2)

        # Single >30-msg session truncated to head 15 + tail 15 in pass1_sample
        single_high, _ = partition_sessions([long_session], {"target_sender": "Me", "max_high_signal_sessions": 5, "sealed_eval_count": 0})
        self.assertNotIn("msg_type", single_high[0]["messages"][0])
        p1 = export_pass1_sample(single_high, "Me")
        self.assertIn("[回: 原话]", p1)
        self.assertIn("[... 省略中间 90 条消息 ...]", p1)
        self.assertIn("#0", p1)
        self.assertIn("#59", p1)
        self.assertNotIn("#30", p1)

        chunks, manifest = export_pass2_chunks(single_high, max_chars_per_chunk=500)
        self.assertEqual(manifest["total_chunks"], len(chunks))
        self.assertTrue(all(len(body) <= 500 for _, body in chunks))

    def test_recall_fail_closed_bigrams_and_turn_boundary_anchor(self) -> None:
        tokens = _tokenize("产品方案abc")
        self.assertIn("产品", tokens)
        self.assertIn("abc", tokens)
        self.assertNotIn("产", tokens)

        with tempfile.TemporaryDirectory() as tmp:
            ep_path = Path(tmp) / "episodes.jsonl"
            rows = [
                {"session_id": "S00001", "scene": "disagreement", "era": "recent", "pool": "normal_agentic", "summary": "吐槽方案", "dialogue": [{"sender": "A", "text": "第一句完整的对话"}, {"sender": "B", "text": "第二句很长很长很长很长很长很长很长的对话"}]},
                {"session_id": "S00002", "scene": "disagreement", "era": "recent", "summary": "缺少pool字段", "dialogue": [{"sender": "B", "text": "不应放行"}]},
                {"session_id": "S00003", "scene": "venting", "era": "recent", "pool": "quarantine_negative", "summary": "崩溃", "dialogue": [{"sender": "B", "text": "隔离"}]},
            ]
            ep_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
            hits = recall_episodes(ep_path, scene="disagreement", query="方案", allow_quarantine=False)
            self.assertEqual([h["session_id"] for h in hits], ["S00001"])

            anchor = format_anchor(hits, max_chars=45)
            self.assertIn("第一句完整的对话", anchor)
            self.assertNotIn("...", anchor)
            self.assertLessEqual(len(anchor), 45)

    def test_cli_processing_layout_and_validate_gates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "processing" / "demo"
            raw_dir = ws / "00_raw"
            raw_dir.mkdir(parents=True)
            chat_file = raw_dir / "chat.jsonl"
            records = []
            for idx in range(12):
                month = (idx % 4) + 7
                t_str = f"2025-{month:02d}-{(idx % 20) + 1:02d} 10:00:00"
                t2_str = f"2025-{month:02d}-{(idx % 20) + 1:02d} 10:00:20"
                records.append({"time": t_str, "sender": "好友A", "text": f"你觉得第{idx}个事靠谱吗？"})
                records.append({"time": t2_str, "sender": "我自己", "text": "说白了不靠谱，别折腾了。"})
            chat_file.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records), encoding="utf-8")
            (ws / "run.yaml").write_text(
                f'chat_export_path: "{chat_file}"\ntarget_sender: "我自己"\npartner_sender: "好友A"\nsealed_eval_count: 3\nmax_high_signal_sessions: 10\n',
                encoding="utf-8",
            )

            summary = run_workspace(ws)
            self.assertTrue(summary["zero_overlap_verified"])
            det = ws / "01_deterministic"
            self.assertTrue((det / "stylometry_brief.md").exists())
            self.assertTrue((det / "pass1_sample.txt").exists())
            self.assertTrue((det / "pass2_chunks" / "manifest.json").exists())
            self.assertTrue((ws / "01_sealed_eval" / "sealed_eval_set.jsonl").exists())

            high_rows = [json.loads(l) for l in (det / "high_signal_sessions.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
            sealed_rows = [json.loads(l) for l in (ws / "01_sealed_eval" / "sealed_eval_set.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
            a_dir = ws / "02_analysis"
            (a_dir / "cognitive_tree.md").write_text(f"If X -> Then Y ({high_rows[0]['session_id']})\n", encoding="utf-8")
            (a_dir / "tension_dossier.md").write_text(f"2025-07 2025-08 2025-09 {high_rows[0]['session_id']}\n", encoding="utf-8")
            (a_dir / "episodes_candidates.jsonl").write_text(json.dumps({"session_id": high_rows[0]["session_id"], "scene": "chat", "pool": "normal_agentic"}) + "\n", encoding="utf-8")
            self.assertTrue(validate_pass2(ws)["ok"])

            (a_dir / "cognitive_tree.md").write_text(f"leak {sealed_rows[0]['session_id']} MBTI\n", encoding="utf-8")
            self.assertFalse(validate_pass2(ws)["ok"])

            self.assertTrue(validate_interview_draft("当时那一瞬间你在想什么？")["ok"])
            self.assertFalse(validate_interview_draft("你为什么这样？是不是回避型依恋？")["ok"])

            sk_dir = ws / "03_compiled" / "cyber-me"
            (sk_dir / "references").mkdir(parents=True)
            (sk_dir / "SKILL.md").write_text("# Skill\n第一人称原声\n", encoding="utf-8")
            (ws / "03_compiled" / "AGENTS_SNIPPET.md").write_text("line1\nline2\n", encoding="utf-8")
            (sk_dir / "references" / "episodes.jsonl").write_text(json.dumps({"session_id": high_rows[0]["session_id"], "scene": "chat", "pool": "normal_agentic"}) + "\n", encoding="utf-8")
            self.assertTrue(validate_skill(ws, "me")["ok"])

            ev_res = eval_stylometry_deviation(det / "stylometry_report.json", chat_file, "我自己")
            self.assertTrue(ev_res["ok"])
            self.assertIn("delta_period", ev_res["metrics"])



    def test_preflight_probe_truncates_text_and_counts_senders(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "raw.jsonl"
            rows = [
                {"time": "2025-01-01 10:00:00", "sender": "A", "text": "这是一条超过二十五个字符的长消息用来测试零正文截断保护功能是否生效", "quote": {"speaker": "B", "text": "hi"}},
                {"time": "2025-01-01 10:01:00", "sender": "B", "text": "短消息"},
            ]
            p.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
            info = probe_export(p, sample_count=2, max_val_chars=25)
            self.assertEqual(info["total_records"], 2)
            self.assertEqual(info["keys"], ["quote", "sender", "text", "time"])
            self.assertTrue(info["truncated_samples"][0]["text"].endswith("..."))
            self.assertEqual(info["truncated_samples"][0]["quote"], "dict")

if __name__ == "__main__":
    unittest.main()
