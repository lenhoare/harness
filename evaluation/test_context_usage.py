"""Regression checks for reading traces during local runs."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from context_usage import LOCAL, requests

HEADER = json.dumps({"url": LOCAL, "request": {"max_tokens": 500}})
ROW = json.dumps({"response": {"usage": {"prompt_tokens": 40, "completion_tokens": 10}}})


class TraceTests(unittest.TestCase):
    def rows(self, text):
        with TemporaryDirectory() as root:
            Path(root, "trace.jsonl").write_text(text)
            return list(requests(Path(root)))

    def test_partial_header(self):
        self.assertEqual(self.rows(HEADER[:10]), [])

    def test_partial_response(self):
        self.assertEqual(self.rows(f"{HEADER}\n{ROW}\n{ROW[:10]}"), [(40, 50, 540)])

    def test_valid_final_response(self):
        self.assertEqual(self.rows(f"{HEADER}\n{ROW}"), [(40, 50, 540)])

    def test_corrupt_complete_lines(self):
        for text in ("bad\n", f"{HEADER}\nbad\n", f"{HEADER}\nbad\n{ROW}"):
            with self.assertRaises(json.JSONDecodeError):
                self.rows(text)


if __name__ == "__main__":
    unittest.main()
