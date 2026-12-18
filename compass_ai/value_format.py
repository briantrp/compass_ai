"""Numbers, money, dates and times as the site shows them (System Settings, language, currency).

Frappe decides the shape: `format_value` reads number_format, float_precision, currency_precision,
date_format and time_format of the user's language or the site. Nothing is formatted by hand here.
The model reads the finished text and must not reformat it (see CORE_PROMPT).
"""

from __future__ import annotations

from typing import Final

import frappe
from frappe.model.meta import get_field_currency, get_field_precision
from frappe.utils import flt, fmt_money
from frappe.utils.formatters import format_value

from compass_ai.constants import FIELD_VALUE_MAX_CHARS
from compass_ai.field_rules import FieldMeta

FORMATTED_TYPES: Final = frozenset({"Currency", "Float", "Percent", "Date", "Datetime", "Time", "Duration"})
RAW_DECIMALS: Final = 6
FALLBACK_FIELDS: Final = ("currency", "company")


def _df(f: FieldMeta) -> frappe._dict:
	return frappe._dict(
		fieldname=f.fieldname, fieldtype=f.fieldtype, options=f.options, precision=f.precision
	)


def currency_dependency(f: FieldMeta) -> str | None:
	"""Field of the same record that holds the currency, so a query can select it as well."""
	if f.fieldtype not in ("Currency", "Float") or not f.options:
		return None
	if ":" not in f.options:
		return f.options
	parts = f.options.split(":")
	return parts[1] if len(parts) == 3 else None


def currency_fallback_fields(f: FieldMeta) -> tuple[str, ...]:
	"""Fields of the record (or of the parent of a child row) that stand in for an empty currency field."""
	return FALLBACK_FIELDS if f.fieldtype == "Currency" and f.options else ()


def _fallback_currency(doc, readable: frozenset[str]) -> str | None:
	"""Document currency, then company currency. Only when `currency` itself is readable: a user who
	may not see it must never get a symbol derived from a different field."""
	if "currency" not in readable:
		return None
	source = doc.get("parent_doc") or doc
	if source is doc and doc.get("parenttype") and doc.get("parent"):
		# a child row has no document currency of its own; the readable check above covers the parent
		meta = frappe.get_meta(doc.parenttype)
		wanted = [name for name in FALLBACK_FIELDS if meta.has_field(name)]
		source = (
			frappe.db.get_value(doc.parenttype, doc.parent, wanted, as_dict=True) if wanted else None
		) or doc
	if code := source.get("currency"):
		return str(code)
	if "company" in readable and (company := source.get("company")):
		return frappe.get_cached_value("Company", company, "default_currency") or None
	return None


def _money(raw: object, df: frappe._dict, doc, readable: frozenset[str]) -> str:
	currency = get_field_currency(df, doc)
	if currency or not df.options:
		return format_value(raw, df, doc)
	fallback = _fallback_currency(doc, readable)
	# no usable currency: a number without symbol beats the wrong symbol
	return fmt_money(raw, precision=get_field_precision(df), currency=fallback)


def format_for_model(raw: object, f: FieldMeta, doc, readable: frozenset[str] = frozenset()) -> str:
	"""`doc` is anything with `doctype`, `name` and `.get` (a Document, a child row or a list row).
	`readable` holds the field names the user may read on the record (the parent for a child row)."""
	if raw is None or raw == "":
		return ""
	df = _df(f)
	text = _money(raw, df, doc, readable) if f.fieldtype == "Currency" else format_value(raw, df, doc)
	return str(text or "")[:FIELD_VALUE_MAX_CHARS]


def currency_raw(raw: object, f: FieldMeta) -> float | None:
	if f.fieldtype != "Currency" or raw is None or raw == "":
		return None
	return round(flt(raw), RAW_DECIMALS)


def format_standard_datetime(raw: object) -> str:
	"""creation and modified of a list row."""
	return str(format_value(raw, {"fieldtype": "Datetime"}) or "") if raw else ""
