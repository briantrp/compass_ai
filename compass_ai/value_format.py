"""Numbers, money, dates and times as the site shows them (System Settings, language, currency).

Frappe decides the shape: `format_value` reads number_format, float_precision, currency_precision,
date_format and time_format of the user's language or the site. Nothing is formatted by hand here.
The model reads the finished text and must not reformat it (see CORE_PROMPT).
"""

from __future__ import annotations

from typing import Final

import frappe
from frappe.model.meta import get_field_precision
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
	return currency_source(f.options)


def currency_source(options: str) -> str | None:
	"""Field named by the options `currency` or `Company:company:default_currency`."""
	if ":" not in options:
		return options
	parts = options.split(":")
	return parts[1] if len(parts) == 3 else None


def own_currency(options: str, doc) -> str | None:
	"""Currency from the fields of this one record. Frappe's `get_field_currency` is not used: it reads
	an empty currency of a child row from the parent in the database, and remembers it for the whole
	request, so a blocked currency would still show as a symbol."""
	source = currency_source(options)
	value = doc.get(source) if source else None
	if value and ":" in options:
		target, _source, field = options.split(":")
		value = frappe.get_cached_value(target, value, field)
	return str(value) if value else None


def _parent_currency(options: str, doc, readable: frozenset[str]) -> str | None:
	"""For a child row without a currency of its own. The parent in memory has lost its blocked and
	unreadable values; the database has not, so there the field must be readable."""
	if ":" in options or not doc.get("parenttype"):
		return None
	parent = getattr(doc, "parent_doc", None)
	if parent is not None:
		return parent.get(options) or None
	if options not in readable or not doc.get("parent"):
		return None
	if not frappe.get_meta(doc.parenttype).has_field(options):
		return None
	return frappe.db.get_value(doc.parenttype, doc.parent, options) or None


def amount_text(raw: object, df: frappe._dict, currency: str | None) -> str:
	"""As `format_value` shows an amount, but with the given currency only: none means no symbol,
	because a number without symbol beats the wrong symbol."""
	return fmt_money(raw, precision=get_field_precision(df, currency=currency), currency=currency)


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


def _amount(raw: object, df: frappe._dict, doc, readable: frozenset[str]) -> str:
	"""A Currency or Float field whose options name a currency."""
	currency = own_currency(df.options, doc) or _parent_currency(df.options, doc, readable)
	if not currency and df.fieldtype == "Currency":
		currency = _fallback_currency(doc, readable)
	return amount_text(raw, df, currency)


def format_for_model(raw: object, f: FieldMeta, doc, readable: frozenset[str] = frozenset()) -> str:
	"""`doc` is anything with `doctype`, `name` and `.get` (a Document, a child row or a list row).
	`readable` holds the field names the user may read on the record (the parent for a child row)."""
	if raw is None or raw == "":
		return ""
	df = _df(f)
	has_currency = f.fieldtype in ("Currency", "Float") and f.options
	text = _amount(raw, df, doc, readable) if has_currency else format_value(raw, df, doc)
	return str(text or "")[:FIELD_VALUE_MAX_CHARS]


def currency_raw(raw: object, f: FieldMeta) -> float | None:
	if f.fieldtype != "Currency" or raw is None or raw == "":
		return None
	return round(flt(raw), RAW_DECIMALS)


def format_standard_datetime(raw: object) -> str:
	"""creation and modified of a list row."""
	return str(format_value(raw, {"fieldtype": "Datetime"}) or "") if raw else ""
