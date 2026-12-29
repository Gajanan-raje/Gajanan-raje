import unittest
import json
from pathlib import Path
from scripts import render_readme_cards

class TestReadmeCards(unittest.TestCase):
    def test_escape(self):
        self.assertEqual(render_readme_cards.esc('test & "quote"'), 'test &amp; &quot;quote&quot;')

    def test_load_valid_json(self):
        tmp = Path("test_data.json")
        tmp.write_text('{"key": "value"}')
        try:
            res = render_readme_cards.load(tmp, {"default": True})
            self.assertEqual(res, {"key": "value"})
        finally:
            if tmp.exists():
                tmp.unlink()

    def test_load_invalid_json(self):
        tmp = Path("test_data.json")
        tmp.write_text('invalid json')
        try:
            res = render_readme_cards.load(tmp, {"default": True})
            self.assertEqual(res, {"default": True})
        finally:
            if tmp.exists():
                tmp.unlink()

if __name__ == "__main__":
    unittest.main()
