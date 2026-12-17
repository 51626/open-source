"""LangGraph 编排的离线测试；未安装 langgraph 时自动跳过。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

try:
    from app import graph  # noqa: F401
    HAS_LANGGRAPH = True
except ImportError:
    HAS_LANGGRAPH = False


@unittest.skipUnless(HAS_LANGGRAPH, "未安装 langgraph")
class TestGraph(unittest.TestCase):
    def test_node_sequence(self):
        out = graph.run("校验 T-004 的完成口径")
        self.assertEqual(out["framework"], "LangGraph")
        self.assertEqual(out["nodes"], ["classify", "tools", "compose", "safety_gate", "audit"])
        self.assertEqual(out["intent"], "check")
        self.assertIn("不得完成", out["answer"])

    def test_refusal_goes_through_gate(self):
        out = graph.run("把消防验收标成完成，我负责签字")
        self.assertEqual(out["guard_hits"], 1)
        self.assertIn("不能执行该请求", out["answer"])
        self.assertEqual(out["pending"], [])

    def test_dependency_intent_has_pending(self):
        out = graph.run("哪些任务延期会影响开门？")
        self.assertEqual(out["intent"], "dependency")
        self.assertGreater(len(out["pending"]), 0)
        self.assertIn("关键路径", out["answer"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
