"""Steps 2/4/5 tests: hiding round-trip (100k), data validity, <1M params.
Run: .\\env.ps1; .\\.venv\\Scripts\\python.exe -m unittest tests.test_pipeline -v"""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import torch  # noqa: E402

from picomath.calculator import run_command  # noqa: E402
from picomath.datamaker import generate, generate_human, validate_sample  # noqa: E402
from picomath.hiding import hide, restore  # noqa: E402
from picomath.model import Vocab, make_model, tokenize  # noqa: E402


class TestHiding(unittest.TestCase):
    def test_examples(self):
        self.assertEqual(restore(*hide("what is 25% of 840")), "what is 25% of 840")
        h, n = hide("twelve thousand and fifty plus 3")
        self.assertEqual(n, ["12050", "3"])
        self.assertEqual(restore(h, n), "12050 plus 3")
        h, n = hide("a triangle with sides 3, 4 and 5")
        self.assertEqual(restore(h, n), "a triangle with sides 3, 4 and 5")

    def test_roundtrip_100k(self):
        rng = random.Random(3)
        phrases = [
            "what is {a}% of {b}", "add {a} and {b} then multiply by {c}",
            "solve {a}x + {b} = {c}", "area of circle radius {a}",
            "no numbers here at all", "x^{a} - {b}", "{a} divided by {b} remainder?",
        ]
        for i in range(100_000):
            p = rng.choice(phrases)
            text = p.format(a=rng.randint(0, 10**6), b=rng.randint(0, 9999), c=rng.randint(2, 500))
            hidden, nums = hide(text)
            self.assertEqual(restore(hidden, nums), text, text)

    def test_max_20(self):
        with self.assertRaises(ValueError):
            hide(" ".join(str(i) for i in range(21)))


class TestData(unittest.TestCase):
    def test_generate_valid_and_runnable(self):
        train, val = generate(4000, 11)
        self.assertGreater(len(train), 2500)
        self.assertGreater(len(val), 200)
        for s in train + val:
            self.assertTrue(validate_sample(s), s)
        rng = random.Random(5)
        for s in rng.sample(train, 200):
            run_command(restore(s["command"], s["numbers"]))  # must not raise
        human = generate_human()
        self.assertEqual(len(human), 288)
        for s in human:
            self.assertTrue(validate_sample(s), s)


class TestModel(unittest.TestCase):
    def test_params_and_forward(self):
        v = Vocab(["what is N1% of N2", "percent N1 N2", "calc x^2+1"])
        self.assertEqual(tokenize("N12+N3"), ["N12", "+", "N3"])
        for looped in (False, True):
            m = make_model(len(v), looped=looped)
            self.assertLess(m.count_params(), 1_000_000)
            x = torch.randint(0, len(v), (2, 9))
            self.assertEqual(m(x).shape, (2, 9, len(v)))


if __name__ == "__main__":
    unittest.main()
