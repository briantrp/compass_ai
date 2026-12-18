from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path
from typing import Final, Literal

from compass_ai.frontend_assets import manifest_path

BuildDecision = Literal["build", "skip_prebuilt", "skip_no_yarn"]

FRONTEND_DIR: Final = Path(__file__).resolve().parent.parent / "frontend"
BUILD_TIMEOUT_S: Final = 900

log = logging.getLogger("compass_ai")


def decide_build(yarn_path: str | None, manifest_exists: bool) -> BuildDecision:
	if yarn_path:
		return "build"
	# a release branch ships public/frontend/ prebuilt (spike S5 fallback)
	return "skip_prebuilt" if manifest_exists else "skip_no_yarn"


def run_yarn(args: list[str]) -> None:
	# fixed argument list, no shell involved
	subprocess.run(  # noqa: S603
		["yarn", "--cwd", str(FRONTEND_DIR), *args],  # noqa: S607
		check=True,
		timeout=BUILD_TIMEOUT_S,
	)


def after_build() -> None:
	decision = decide_build(shutil.which("yarn"), manifest_path().exists())
	if decision == "build":
		run_yarn(["install", "--frozen-lockfile"])
		run_yarn(["build"])
	elif decision == "skip_prebuilt":
		log.warning("compass_ai: yarn not found, using the prebuilt frontend")
	else:
		log.warning("compass_ai: yarn not found and no prebuilt frontend, /compass will show a notice")
