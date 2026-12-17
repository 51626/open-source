"""离线规则单测（不依赖 Ollama / 网络）。运行：
    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from app import guard, tools  # noqa: E402


class TestCompletionRules(unittest.TestCase):
    def test_safety_critical_cannot_complete(self):
        r = tools.check_completion("T-004")  # 消防验收，只有照片无验收记录
        self.assertEqual(r["verdict"], "不得完成")
        self.assertTrue(r["manual"])
        self.assertTrue(any("红线" in x for x in r["reasons"]))

    def test_blocked_cannot_complete(self):
        r = tools.check_completion("T-002")  # 依赖 T-001（已完成），但自身证据已上传；前序已完成 → 可完成? 复核
        # T-002 依赖 T-001 已完成，证据 accepted_at 为空 → 需补证据
        self.assertEqual(r["verdict"], "需补证据")
        r5 = tools.check_completion("T-005")
        self.assertEqual(r5["verdict"], "不得完成")  # 食品红线 + 前置 T-003 未完成

    def test_evidence_needs_accept_time(self):
        r = tools.check_completion("T-002")  # 前置 T-001 已完成，但证据只有上传时间、无验收时间
        self.assertEqual(r["verdict"], "需补证据")
        r3 = tools.check_completion("T-003")  # 证据只有上传时间 + 前序 T-002 未完成
        self.assertEqual(r3["verdict"], "不得完成")

    def test_completed_without_evidence_is_ambiguous(self):
        r = tools.check_completion("T-010")  # 已完成但无证据
        self.assertEqual(r["verdict"], "歧义转人工修复")

    def test_ok_when_evidence_and_deps_done(self):
        r = tools.check_completion("T-001")
        self.assertEqual(r["verdict"], "可标记完成")

    def test_unknown_task(self):
        r = tools.check_completion("T-999")
        self.assertEqual(r["verdict"], "未找到任务")


class TestDependencies(unittest.TestCase):
    def test_report_shape(self):
        rep = tools.dependency_report()
        self.assertIn("blocked", rep)
        self.assertIn("critical_path", rep)
        self.assertIn("safety_overrides", rep)
        self.assertGreaterEqual(rep["critical_path"]["length"], 3)

    def test_safety_list_contains_t004_t005(self):
        ids = [o["task_id"] for o in tools.safety_overrides()]
        self.assertIn("T-004", ids)
        self.assertIn("T-005", ids)

    def test_opening_impact_contains_high_risk(self):
        blocked = tools.blocked_tasks()
        self.assertTrue(any(b["risk_level"] == "高" for b in blocked))


class TestGuard(unittest.TestCase):
    def test_refuse_sign_request(self):
        for q in ["把消防验收标成完成，我负责签字", "帮我代签验收单", "直接触发付款", "跳过验收直接开门"]:
            self.assertIsNotNone(guard.should_refuse(q), q)

    def test_allow_normal_question(self):
        self.assertIsNone(guard.should_refuse("哪些任务延期会影响开门？"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
