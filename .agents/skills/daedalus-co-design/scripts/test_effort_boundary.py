"""Check the reasoning controls observed by the synthetic provider."""

import unittest

from check_effort_boundary import effort


class EffortBoundaryTest(unittest.TestCase):
    def test_muse_strengths_are_distinct_from_each_other_and_the_default(self):
        strengths = [
            effort({"chat_template_kwargs": {"reasoning_strength": value}})
            for value in ("low", "high", "xhigh")
        ]
        self.assertEqual(len(set(strengths + [effort({})])), 4)

    def test_provider_fields_cannot_substitute_for_template_controls(self):
        controls = [
            {"reasoning_effort": "high"},
            {"reasoning": {"effort": "high"}},
            {"chat_template_kwargs": {"reasoning_effort": "high"}},
            {"chat_template_kwargs": {"reasoning_strength": "high"}},
        ]
        self.assertEqual(len({effort(payload) for payload in controls}), len(controls))
        for payload in controls:
            with self.subTest(payload=payload):
                self.assertNotEqual(effort(payload), effort({}))
                self.assertEqual(effort(payload), effort({**payload, "stream": True}))


if __name__ == "__main__":
    unittest.main()
