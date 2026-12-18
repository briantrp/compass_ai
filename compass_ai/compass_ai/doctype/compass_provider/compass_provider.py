from __future__ import annotations

from urllib.parse import urlparse

import frappe
from frappe import _
from frappe.model.document import Document

from compass_ai.admin_service import reset_approval_on_change
from compass_ai.audit import emit_provider_change
from compass_ai.providers import host_port

MAX_URL_LENGTH = 300


def url_problem(url: str) -> str | None:
	"""None for a valid base URL, else one of: too_long, scheme, host, credentials, query."""
	if len(url) > MAX_URL_LENGTH:
		return "too_long"
	try:
		parsed = urlparse(url.strip())
		parsed.port  # noqa: B018 - raises ValueError on a broken port
	except ValueError:
		return "host"
	if parsed.scheme.lower() not in ("https", "http"):
		return "scheme"
	if not parsed.hostname:
		return "host"
	if parsed.username or parsed.password:
		return "credentials"
	if parsed.query or parsed.fragment:
		return "query"
	return None


class CompassProvider(Document):
	def validate(self) -> None:
		self._check_base_url()
		reset_approval_on_change(self)
		# validate runs before Frappe replaces the typed key with stars (document.py:728-729 before :1084)
		self.flags.api_key_changed = bool(self.api_key) and not self.is_dummy_password(self.api_key)
		if not self.allow_private_address:
			self.approved_address = ""
		before = self.get_doc_before_save()
		if before is None:
			return
		if host_port(before.base_url) != host_port(self.base_url):
			self.allow_private_address = 0
			self.approved_address = ""
		if self._connection_changed(before):
			self.last_test_ok = 0
			self.last_test_at = None
			self.last_test_error_kind = ""
			self.embedding_dimension = 0

	def _connection_changed(self, before: Document) -> bool:
		return (
			before.base_url != self.base_url or before.model != self.model or bool(self.flags.api_key_changed)
		)

	def _check_base_url(self) -> None:
		messages = {
			"too_long": _("The base URL is too long."),
			"scheme": _(
				"The base URL must start with https:// (http:// only for an approved private address)."
			),
			"host": _("The base URL needs a host name."),
			"credentials": _("The base URL must not contain credentials."),
			"query": _("The base URL must not contain a query or a fragment."),
		}
		problem = url_problem(self.base_url or "")
		if problem:
			frappe.throw(messages[problem])

	def after_insert(self) -> None:
		emit_provider_change(self, "created")

	def on_update(self) -> None:
		before = self.get_doc_before_save()
		if before is not None:  # a new document is reported by after_insert
			emit_provider_change(self, "updated", before)

	def on_trash(self) -> None:
		fields = ("chat_provider", "embedding_provider")
		in_use = {frappe.db.get_single_value("Compass Settings", f) for f in fields}
		if self.name in in_use:
			frappe.throw(
				_("Provider {0} is in use. Choose another provider in Compass Settings first.").format(
					self.name
				),
				frappe.LinkExistsError,
			)
		emit_provider_change(self, "deleted")
