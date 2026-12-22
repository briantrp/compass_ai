"""Frappe edge of the guardrails: which of the switchable kinds the admin wants redacted."""

from __future__ import annotations

import frappe
from frappe.utils import cint

from compass_ai.types import RedactionOptions


def current_options() -> RedactionOptions:
	"""An unset value counts as on: only an explicit untick sends these numbers to a provider."""
	settings = frappe.get_cached_doc("Compass Settings")

	def on(fieldname: str) -> bool:
		value = settings.get(fieldname)
		return value is None or bool(cint(value))

	return RedactionOptions(cards=on("redact_payment_cards"), ibans=on("redact_ibans"))
