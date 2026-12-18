from __future__ import annotations

import ast
import importlib.util
from pathlib import Path

from frappe.tests import UnitTestCase

APP_DIR = Path(__file__).resolve().parents[2]
SECTION_PREFIXES = ("[", "#", "execute:")


class TestAppSkeleton(UnitTestCase):
	def test_hooks_module_imports_nothing_but_future(self):
		# hooks.py is declaration only; work at import time slows every request.
		source = (APP_DIR / "hooks.py").read_text()
		tree = ast.parse(source)
		for node in ast.walk(tree):
			if isinstance(node, ast.Import):
				self.fail("hooks.py must not use plain imports")
			if isinstance(node, ast.ImportFrom):
				self.assertEqual(node.module, "__future__")
		self.assertIn("frappe", source.split("required_apps", 1)[1].splitlines()[0])

	def test_patches_txt_matches_patch_files(self):
		listed = set()
		for raw in (APP_DIR / "patches.txt").read_text().splitlines():
			line = raw.strip()
			if not line or line.startswith(SECTION_PREFIXES):
				continue
			module = line.split()[0]
			self.assertIsNotNone(importlib.util.find_spec(module), f"patch module missing: {module}")
			listed.add(module)

		patch_dir = APP_DIR / "patches"
		if not patch_dir.exists():
			return
		for path in patch_dir.rglob("*.py"):
			if path.name == "__init__.py":
				continue
			dotted = "compass_ai." + ".".join(path.relative_to(APP_DIR).with_suffix("").parts)
			self.assertIn(dotted, listed, f"patch file not listed in patches.txt: {dotted}")
