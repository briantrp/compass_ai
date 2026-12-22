from __future__ import annotations

import json
import tempfile
from pathlib import Path

from frappe.tests import UnitTestCase

from compass_ai import frontend_assets as fa

MANIFEST = {
	"src/main.ts": {
		"file": "assets/main-Abc123.js",
		"css": ["assets/main-Def456.css"],
		"imports": ["_vendor-Xyz.js"],
		"isEntry": True,
	},
	"_vendor-Xyz.js": {"file": "assets/vendor-Xyz.js", "imports": ["_vendor-Xyz.js"]},
}


class TestFrontendAssets(UnitTestCase):
	def test_entry_assets_carry_hash_and_base(self):
		assets = fa.entry_assets(MANIFEST, "src/main.ts")
		self.assertIsNotNone(assets)
		self.assertEqual(assets.js, "/assets/compass_ai/frontend/assets/main-Abc123.js")
		self.assertEqual(assets.css, ("/assets/compass_ai/frontend/assets/main-Def456.css",))
		self.assertEqual(assets.preload, ("/assets/compass_ai/frontend/assets/vendor-Xyz.js",))
		for url in (assets.js, *assets.css, *assets.preload):
			self.assertTrue(url.startswith(fa.ASSET_BASE))
			self.assertNotIn("?v=", url)

	def test_missing_entry_gives_none(self):
		self.assertIsNone(fa.entry_assets(MANIFEST, "src/other.ts"))
		self.assertIsNone(fa.entry_assets({"src/main.ts": {"css": []}}, "src/main.ts"))
		self.assertIsNone(fa.entry_file(MANIFEST, "nope"))

	def test_entry_file_returns_url(self):
		self.assertEqual(fa.entry_file(MANIFEST, "src/main.ts"), fa.ASSET_BASE + "assets/main-Abc123.js")

	def test_asset_url_rejects_traversal_and_absolute(self):
		with self.assertRaises(ValueError):
			fa.asset_url("../secret")
		with self.assertRaises(ValueError):
			fa.asset_url("/etc/passwd")
		with self.assertRaises(ValueError):
			fa.asset_url("a/../b")

	def test_entry_with_traversal_in_manifest_raises(self):
		with self.assertRaises(ValueError):
			fa.entry_assets({"src/main.ts": {"file": "../x.js"}}, "src/main.ts")

	def test_preload_is_capped(self):
		manifest = {"e": {"file": "e.js", "imports": [f"c{i}" for i in range(40)]}}
		for i in range(40):
			manifest[f"c{i}"] = {"file": f"c{i}.js"}
		self.assertEqual(len(fa.entry_assets(manifest, "e").preload), fa.MAX_PRELOAD)

	def test_read_manifest_cases(self):
		with tempfile.TemporaryDirectory() as tmp:
			good = Path(tmp) / "good.json"
			good.write_text(json.dumps(MANIFEST))
			bad = Path(tmp) / "bad.json"
			bad.write_text("{not json")
			arr = Path(tmp) / "arr.json"
			arr.write_text("[1]")
			self.assertEqual(fa.read_manifest(good), MANIFEST)
			self.assertIsNone(fa.read_manifest(bad))
			self.assertIsNone(fa.read_manifest(arr))
			self.assertIsNone(fa.read_manifest(Path(tmp) / "missing.json"))

	def test_manifest_path_sits_in_public_frontend(self):
		self.assertEqual(fa.manifest_path().parts[-4:], ("public", "frontend", ".vite", "manifest.json"))


class TestDeskAssets(UnitTestCase):
	def test_none_without_manifest_or_bubble_entry(self):
		self.assertIsNone(fa.desk_assets(None))
		self.assertIsNone(fa.desk_assets({}))
		self.assertIsNone(fa.desk_assets(MANIFEST))

	def test_bubble_and_fonts(self):
		manifest = {
			**MANIFEST,
			"src/bubble.ts": {"file": "assets/bubble-A1.js", "css": ["assets/bubble-B2.css"], "imports": []},
			"src/styles/fonts.css": {"file": "assets/fonts-C3.css"},
		}
		assets = fa.desk_assets(manifest)
		self.assertIsNotNone(assets)
		self.assertEqual(assets.bubble_js, "/assets/compass_ai/frontend/assets/bubble-A1.js")
		self.assertEqual(assets.bubble_css, ("/assets/compass_ai/frontend/assets/bubble-B2.css",))
		self.assertEqual(assets.fonts_css, "/assets/compass_ai/frontend/assets/fonts-C3.css")

	def test_missing_fonts_entry_is_empty(self):
		manifest = {"src/bubble.ts": {"file": "assets/bubble-A1.js"}}
		self.assertEqual(fa.desk_assets(manifest).fonts_css, "")


class TestPageEntry(UnitTestCase):
	def test_settings_and_skills_use_the_tailwind_3_bundle(self):
		for path in ("/compass/settings", "/compass/settings/general", "/compass/settings/skills/x"):
			self.assertEqual(fa.page_entry(path), fa.MAIN_ENTRY)

	def test_agents_use_the_bundle_of_the_settings_pages(self):
		for path in ("/compass/agents", "/compass/agents/new"):
			self.assertEqual(fa.page_entry(path), fa.MAIN_ENTRY)

	def test_everything_else_is_chat(self):
		for path in (
			"/compass",
			"/compass/chat",
			"/compass/chat/abc",
			"/compass/settingsfoo",
			"/compass/agentsfoo",
			"/compass/x",
		):
			self.assertEqual(fa.page_entry(path), fa.CHAT_ENTRY)


class TestBuiltManifestIsStyled(UnitTestCase):
	"""A page must never ship without CSS: each page entry of the real build carries a stylesheet."""

	def setUp(self):
		self.manifest = fa.read_manifest(fa.manifest_path())
		if self.manifest is None:
			self.skipTest("frontend is not built")

	def test_each_page_entry_has_css(self):
		for entry in (fa.MAIN_ENTRY, fa.CHAT_ENTRY):
			assets = fa.entry_assets(self.manifest, entry)
			self.assertIsNotNone(assets, entry)
			self.assertTrue(assets.css, f"{entry} has no CSS in the manifest")

	def test_bubble_carries_its_css_inside_the_bundle(self):
		# the bubble adopts its CSS in a shadow root, so it is inlined into the script instead of listed
		bubble = fa.entry_assets(self.manifest, fa.BUBBLE_ENTRY)
		self.assertIsNotNone(bubble)
		script = fa.manifest_path().parent.parent / self.manifest[fa.BUBBLE_ENTRY]["file"]
		text = script.read_text(encoding="utf-8")
		self.assertIn(":host", text)
		self.assertIn("tailwindcss", text)
