"""Regression tests for the two upstream issues fixed here (github.com/ahtx/vectorfall #1, #2).

Each test pins the *rule*, not the incident: a label that exists is reused, and a long
model's first parameter is the job. CPU only — no cupy, no torch.

Issue #3 (market source errors) is handled in upstream 0.1.1 and stays open there for the
live refresh; these tests no longer duplicate that cache path.
"""
import ast
import pathlib
import unittest

from app import graph as G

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


class LabelResolutionTest(unittest.TestCase):
    def test_rules_are_shared_with_the_model_layer(self):
        """Issue #1: app.models.vlm._nid must delegate to app.graph.resolve_ref (one rule, one test)."""
        kaynak = (KOK / "vlm.py").read_text(encoding="utf-8")
        self.assertIn("G.resolve_ref(b, ref)", kaynak)
        self.assertIn("creates a node", G.resolve_ref.__doc__ or "")      # the creating rule is documented


if __name__ == "__main__":
    unittest.main()
