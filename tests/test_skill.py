#!/usr/bin/env python3
"""Self-tests for the html-dashboard-skill repository (stdlib only)."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def run(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=str(cwd or ROOT), capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


class DashboardSkillTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory(prefix="dash-test-")
        cls.out = Path(cls.tmp.name)
        gen = run([PY, "examples/sales-overview/generate.py"])
        assert gen.returncode == 0, gen.stderr
        cls.html = cls.out / "sales-overview.html"
        build = run([PY, "tools/build_dashboard.py",
                     "--data", "examples/sales-overview/data.json",
                     "--out", str(cls.html)])
        assert build.returncode == 0, build.stderr

    @classmethod
    def tearDownClass(cls) -> None:
        cls.tmp.cleanup()

    def test_generate_is_deterministic_and_committed(self) -> None:
        committed = (ROOT / "examples/sales-overview/data.json").read_bytes()
        first = run([PY, "examples/sales-overview/generate.py"])
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual((ROOT / "examples/sales-overview/data.json").read_bytes(), committed)
        data = json.loads(committed)
        self.assertEqual(data["meta"]["data_as_of"], max(r["date"] for r in data["rows"]))

    def test_build_is_deterministic(self) -> None:
        second = self.out / "again.html"
        res = run([PY, "tools/build_dashboard.py",
                   "--data", "examples/sales-overview/data.json", "--out", str(second)])
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(hashlib.sha256(self.html.read_bytes()).hexdigest(),
                         hashlib.sha256(second.read_bytes()).hexdigest())

    def test_preflight_passes(self) -> None:
        res = run([PY, "tools/preflight.py", "--html", str(self.html),
                   "--today", "2026-12-30", "--max-lag-days", "7", "--min-rows", "rows=1000"])
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("PASS", res.stdout)

    def test_render_check_passes_or_skips(self) -> None:
        res = run([PY, "tools/render_check.py", "--html", str(self.html),
                   "--min-kpi", "4", "--min-canvas", "2", "--min-table-rows", "5",
                   "--expect-text", "经营总览"])
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        lines = [ln for ln in res.stdout.strip().splitlines() if ln.strip()]
        self.assertTrue(res.stdout.startswith("SKIP") or (lines and lines[-1].startswith("PASS")),
                        res.stdout)

    def test_preflight_catches_broken_inline_script(self) -> None:
        bad = self.out / "bad-script.html"
        original = self.html.read_text(encoding="utf-8")
        broken = original.replace("</body>", "<script>var broken = ;</script></body>", 1)
        bad.write_text(broken, encoding="utf-8")
        res = run([PY, "tools/preflight.py", "--html", str(bad), "--skip-meta-check"])
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("J1", res.stdout)

    def test_preflight_catches_external_dependency(self) -> None:
        bad = self.out / "bad-external.html"
        original = self.html.read_text(encoding="utf-8")
        external = '<script src="https://' + 'cdn.example.com/lib.js"></script>\n</head>'
        bad.write_text(original.replace("</head>", external, 1), encoding="utf-8")
        res = run([PY, "tools/preflight.py", "--html", str(bad), "--skip-meta-check"])
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("O1", res.stdout)

    def test_preflight_catches_placeholder_residue(self) -> None:
        bad = self.out / "bad-placeholder.html"
        original = self.html.read_text(encoding="utf-8")
        bad.write_text(original.replace("</body>", "<!-- __DATA_JSON__ --></body>", 1), encoding="utf-8")
        res = run([PY, "tools/preflight.py", "--html", str(bad), "--skip-meta-check"])
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("P1", res.stdout)

    def test_build_rejects_missing_title(self) -> None:
        bad_data = self.out / "bad.json"
        bad_data.write_text(json.dumps({"meta": {}, "rows": []}), encoding="utf-8")
        res = run([PY, "tools/build_dashboard.py", "--data", str(bad_data),
                   "--out", str(self.out / "bad.html")])
        self.assertNotEqual(res.returncode, 0)

    def test_theme_preview_builds(self) -> None:
        preview = self.out / "themes.html"
        res = run([PY, "tools/build_theme_preview.py", "--out", str(preview)])
        self.assertEqual(res.returncode, 0, res.stderr)
        text = preview.read_text(encoding="utf-8")
        for key in ("slate-dark", "emerald-dark", "paper-light", "ocean-light", "gold-dark", "minimal-light"):
            self.assertIn(f'id="{key}"', text)

    def test_scan_leaks_clean_repo(self) -> None:
        res = run([PY, "tools/scan_leaks.py"])
        self.assertEqual(res.returncode, 0, res.stdout)

    def test_scan_leaks_detects_secret(self) -> None:
        leak_dir = self.out / "leak-repo"
        leak_dir.mkdir(exist_ok=True)
        token = "AKIA" + "ABCDEFGHIJKLMNOP"
        (leak_dir / "notes.txt").write_text("key=" + token + "\n", encoding="utf-8")
        res = run([PY, "tools/scan_leaks.py", "--root", str(leak_dir)])
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("SECRET_KEY", res.stdout)

    def test_data_contract_conservation(self) -> None:
        data = json.loads((ROOT / "examples/sales-overview/data.json").read_text(encoding="utf-8"))
        rows = data["rows"]
        total = sum(r["revenue"] for r in rows)
        for dim in data["dimensions"]:
            key = dim["key"]
            parts = sum(sum(r["revenue"] for r in rows if r[key] == opt) for opt in dim["options"])
            self.assertAlmostEqual(parts, total, places=2)
        for r in rows:
            self.assertLessEqual(r["gross_profit"], r["revenue"])
            self.assertGreater(r["orders"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
