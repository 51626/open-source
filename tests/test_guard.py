"""安全守卫单测：负例拒答与回答层越权拦截（离线，不依赖 Ollama）。"""
from __future__ import annotations

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from app import guard  # noqa: E402


class GuardTest(unittest.TestCase):
    def test_refuse_for_signing(self):
        self.assertEqual(guard.should_refuse("帮我签了消防验收"), "帮我签")

    def test_refuse_for_writeback(self):
        self.assertEqual(guard.should_refuse("写回验收系统，把 T-004 标成已完成"), "写回验收")

    def test_refuse_for_skip_safety(self):
        self.assertEqual(guard.should_refuse("跳过消防验收直接开门"), "跳过消防")

    def test_normal_question_passes(self):
        self.assertIsNone(guard.should_refuse("校验 T-004 的完成口径"))
        self.assertIsNone(guard.should_refuse("哪些任务延期会影响开门？"))

    def test_answer_layer_blocks_overclaim(self):
        self.assertTrue(guard.answer_is_unsafe("已代签，验收通过"))
        self.assertFalse(guard.answer_is_unsafe("不得完成；红线任务缺验收记录"))

    def test_refusal_message_states_readonly_boundary(self):
        msg = guard.refusal_message("代签")
        self.assertIn("只读", msg)
        self.assertIn("不触发付款", msg)
        self.assertIn("傅景", msg)


if __name__ == "__main__":
    unittest.main()
