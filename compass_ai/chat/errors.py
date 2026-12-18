from __future__ import annotations

from typing import NoReturn

import frappe


def reject(code: str, message: str) -> NoReturn:
	"""Same wire form as api.guards.coded (P08). Kept here because chat/ must not import api/."""
	frappe.throw(f"{code}: {message}", frappe.ValidationError)
