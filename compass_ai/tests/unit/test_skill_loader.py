from __future__ import annotations

import tempfile
from pathlib import Path
from unittest import mock

import frappe
from frappe.tests import IntegrationTestCase

from compass_ai.skills import loader
from compass_ai.types import ToolSpec

HOOK = "compass_ai.skills.loader.iter_hook_entries"


def write(base: Path, folder: str, head: str, body: str = "Body text") -> Path:
	d = base / "skills" / folder
	d.mkdir(parents=True, exist_ok=True)
	f = d / "SKILL.md"
	f.write_text(f"---\n{head}\n---\n{body}\n", encoding="utf-8")
	return f


class TestParse(IntegrationTestCase):
	def test_parse(self):
		head, body = loader.parse_skill_file("---\nname: a\ndescription: b\n---\nHello\n")
		self.assertEqual((head["name"], body), ("a", "Hello"))
		self.assertIsNone(loader.parse_skill_file("no head"))
		self.assertIsNone(loader.parse_skill_file("---\n: : [\n---\nx"))
		self.assertIsNone(loader.parse_skill_file("---\n- a list\n---\nx"))


class TestHookSkills(IntegrationTestCase):
	def setUp(self):
		self._tmp = tempfile.TemporaryDirectory()
		self.root = Path(self._tmp.name).resolve() / "app"
		self.root.mkdir()
		loader.clear_cache()
		self.patches = [
			mock.patch(HOOK, lambda hook: iter([("demo", "skills")])),
			mock.patch("frappe.get_app_path", lambda app, *a: str(self.root)),
		]
		for p in self.patches:
			p.start()

	def tearDown(self):
		for p in self.patches:
			p.stop()
		loader.clear_cache()
		self._tmp.cleanup()

	def names(self) -> list[str]:
		loader.clear_cache()
		return [s.name for s in loader.hook_skills()]

	def test_valid_skill_and_description_cut(self):
		write(self.root, "good", "name: good\ndescription: " + "x" * 400)
		specs = loader.hook_skills()
		self.assertEqual([s.name for s in specs], ["good"])
		self.assertEqual(len(specs[0].description), 300)
		self.assertEqual(
			(specs[0].kind, specs[0].key, loader.display_name(specs[0])),
			("skill", "skill:demo:good", "demo/good"),
		)

	def test_bad_files_are_skipped_and_do_not_stop_others(self):
		write(self.root, "good", "name: good\ndescription: ok")
		write(self.root, "mismatch", "name: other\ndescription: ok")
		write(self.root, "Bad_Name", "name: Bad_Name\ndescription: ok")
		write(self.root, "nodesc", "name: nodesc\ndescription: ''")
		write(self.root, "broken", "name: [unclosed")
		(self.root / "skills" / "nohead").mkdir()
		(self.root / "skills" / "nohead" / "SKILL.md").write_text("just text")
		write(self.root, "big", "name: big\ndescription: ok", "x" * (21 * 1024))
		self.assertEqual(self.names(), ["good"])

	def test_symlink_out_of_app_and_folder_outside(self):
		with tempfile.TemporaryDirectory() as other:
			secret = Path(other) / "SKILL.md"
			secret.write_text("---\nname: link\ndescription: leak\n---\nsecret")
			d = self.root / "skills" / "link"
			d.mkdir(parents=True)
			(d / "SKILL.md").symlink_to(secret)
			self.assertEqual(self.names(), [])
		with mock.patch(HOOK, lambda hook: iter([("demo", "../outside")])):
			self.assertEqual(self.names(), [])

	def test_warning_has_no_file_content(self):
		write(self.root, "bad", "name: nope\ndescription: SECRET-DESC", "SECRET-BODY")
		with mock.patch("frappe.logger") as logger:
			self.names()
		logged = str(logger.return_value.warning.call_args_list)
		self.assertIn("skipped", logged)
		self.assertNotIn("SECRET", logged)

	def test_load_text_rereads_file_and_respects_switch(self):
		write(self.root, "good", "name: good\ndescription: ok", "Real text")
		spec = loader.hook_skills()[0]
		with mock.patch("compass_ai.skills.loader.is_enabled", lambda s: False):
			self.assertIsNone(loader.load_skill_text("demo/good"))
			self.assertEqual(loader.skill_state("demo/good"), "disabled")
		with mock.patch("compass_ai.skills.loader.is_enabled", lambda s: True):
			self.assertEqual(loader.load_skill_text("demo/good"), "Real text")
			self.assertIsNone(loader.load_skill_text("../etc/passwd"))
			self.assertEqual(loader.skill_state("nope"), "missing")
		self.assertIsInstance(spec, ToolSpec)


class TestCatalog(IntegrationTestCase):
	def setUp(self):
		frappe.db.rollback()

	def specs(self, n: int, desc: str = "d") -> tuple[ToolSpec, ...]:
		return tuple(
			ToolSpec(f"s{i:02d}", desc, {}, "", True, "compass", "manual", "skill") for i in range(n)
		)

	def test_catalog_is_limited_one_line_and_override_hides(self):
		many = self.specs(50, "a\nb " + "y" * 300)
		with (
			mock.patch.object(loader, "skill_specs", lambda: many),
			mock.patch.object(loader, "is_enabled", lambda s: s.name != "s01"),
		):
			lines = loader.catalog_lines()
		self.assertEqual(len(lines), 40)
		self.assertNotIn("- s01:", "\n".join(lines))
		for line in lines:
			self.assertNotIn("\n", line)
			self.assertLessEqual(len(line.split(": ", 1)[1]), 160)
