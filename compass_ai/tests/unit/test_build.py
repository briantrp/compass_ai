from __future__ import annotations

import inspect
from unittest.mock import patch

from frappe.tests import UnitTestCase

from compass_ai import build


class TestBuild(UnitTestCase):
	def test_decide_build_three_states(self):
		self.assertEqual(build.decide_build("/usr/bin/yarn", False), "build")
		self.assertEqual(build.decide_build("/usr/bin/yarn", True), "build")
		self.assertEqual(build.decide_build(None, True), "skip_prebuilt")
		self.assertEqual(build.decide_build(None, False), "skip_no_yarn")

	def test_after_build_runs_install_then_build(self):
		with (
			patch.object(build.shutil, "which", return_value="/usr/bin/yarn"),
			patch.object(build, "run_yarn", autospec=True) as run,
		):
			build.after_build()
		self.assertEqual(
			[c.args[0] for c in run.call_args_list], [["install", "--frozen-lockfile"], ["build"]]
		)

	def test_after_build_skips_without_yarn(self):
		with (
			patch.object(build.shutil, "which", return_value=None),
			patch.object(build, "run_yarn", autospec=True) as run,
		):
			build.after_build()
		run.assert_not_called()

	def test_run_yarn_uses_argument_list_without_shell(self):
		with patch.object(build.subprocess, "run", autospec=True) as run:
			build.run_yarn(["build"])
		args, kwargs = run.call_args
		self.assertEqual(args[0][0], "yarn")
		self.assertTrue(kwargs["check"])
		self.assertNotIn("shell", kwargs)
		self.assertNotIn("shell=True", inspect.getsource(build))
