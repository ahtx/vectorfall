"""Regression tests for the three upstream issues (github.com/ahtx/vectorfall #1, #2, #3).

Each test pins the *rule*, not the incident: a label that exists is reused, a long model's
first parameter is the job, and a source that returns nothing becomes a plain 400 instead of
a traceback. CPU only — no cupy, no torch.
"""
import ast
import pathlib
import unittest

from app import graph as G
from app import marketdata as MD

KOK = pathlib.Path(__file__).resolve().parents[1] / "app" / "models"


def _long_models():
    """(file, function, first parameter) for every model registered with long=True."""
    out = []
    for p in sorted(KOK.glob("*.py")):
        for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for d in node.decorator_list:
                if not isinstance(d, ast.Call):
                    continue
                if any(kw.arg == "long" and getattr(kw.value, "value", False) is True for kw in d.keywords):
                    first = node.args.args[0].arg if node.args.args else ""
                    out.append((p.name, node.name, first, node.lineno))
    return out


class LongModelSignatureTest(unittest.TestCase):
    def test_every_long_model_takes_the_job_first(self):
        """Issue #2: registry.call/start do fn(job, **params); a model whose first parameter is
        one of its own fields dies with "got multiple values for argument '<field>'"."""
        bad = [(f, n, a, ln) for f, n, a, ln in _long_models() if a != "job"]
        self.assertEqual(bad, [], "long models must be def f(job, ...): {}".format(bad))
        self.assertIn("futures_check", [n for _f, n, _a, _ln in _long_models()])


class SourceDownTest(unittest.TestCase):
    def test_empty_download_is_a_plain_error(self):
        """Issue #3: json.loads(None) turned a dead download into a 500 traceback."""
        with self.assertRaises(MD.SourceDown) as e:
            MD._json(None, "the S&P 500 list on Wikipedia")
        self.assertIn("returned nothing", str(e.exception))
        self.assertIn("S&P 500", str(e.exception))
        self.assertIsInstance(e.exception, ValueError)                     # → 400 bad_input, not 500

    def test_non_json_download_names_the_source(self):
        with self.assertRaises(MD.SourceDown) as e:
            MD._json(b"<html>rate limited</html>", "the SEC ticker list")
        self.assertIn("did not return JSON", str(e.exception))

    def test_text_download(self):
        self.assertEqual(MD._text(b"abc", "x"), "abc")
        with self.assertRaises(MD.SourceDown):
            MD._text(None, "the S&P 500 change history on Wikipedia")


class RefreshPathTest(unittest.TestCase):
    """particles.refresh --source sp500 walks Wikipedia → SEC → Yahoo; the first dead download
    must stop the run with a named error, not with json.loads(None)."""

    def setUp(self):
        import tempfile
        self.tmp = tempfile.TemporaryDirectory()
        self.eski = MD.ROOT
        MD.ROOT = self.tmp.name
        self._get = MD._get

    def tearDown(self):
        MD.ROOT = self.eski
        MD._get = self._get
        self.tmp.cleanup()

    def test_dead_wikipedia_download_stops_with_a_name(self):
        MD._get = lambda *a, **k: None                                      # the network answers nothing
        with self.assertRaises(MD.SourceDown) as e:
            MD.constituents(refresh=True)
        self.assertIn("Wikipedia", str(e.exception))
        self.assertIn("returned nothing", str(e.exception))

    def test_dead_sec_download_stops_with_a_name(self):
        MD._get = lambda *a, **k: None
        with self.assertRaises(MD.SourceDown) as e:
            MD.ticker_ciks(refresh=True)
        self.assertIn("SEC", str(e.exception))


class LabelResolutionTest(unittest.TestCase):
    def test_rules_are_shared_with_the_model_layer(self):
        """Issue #1: app.models.vlm._nid must delegate to app.graph.resolve_ref (one rule, one test)."""
        kaynak = (KOK / "vlm.py").read_text(encoding="utf-8")
        self.assertIn("G.resolve_ref(b, ref)", kaynak)
        self.assertIn("creates a node", G.resolve_ref.__doc__ or "")      # the creating rule is documented


if __name__ == "__main__":
    unittest.main()
