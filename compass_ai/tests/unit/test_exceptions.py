from __future__ import annotations

from frappe.tests import UnitTestCase

from compass_ai import exceptions as exc
from compass_ai.exceptions import ProviderError, user_message

KINDS = {
	exc.ProviderAuthError: "auth",
	exc.ProviderTimeout: "timeout",
	exc.ProviderRateLimit: "rate_limit",
	exc.ProviderContextLength: "context_length",
	exc.ProviderContentFilter: "content_filter",
	exc.ProviderUnreachable: "unreachable",
	exc.ProviderBadResponse: "bad_response",
	exc.EgressBlocked: "egress_blocked",
}


class TestExceptions(UnitTestCase):
	def test_user_message_every_provider_kind_returns_text_without_detail(self):
		for cls in KINDS:
			error = cls("SECRET-DETAIL")
			text = user_message(error.kind)
			self.assertTrue(text)
			self.assertNotIn("SECRET-DETAIL", text)

	def test_user_message_unknown_kind_returns_internal_text_with_id(self):
		self.assertIn("abc123", user_message("nonsense", id="abc123"))

	def test_provider_error_subclass_kinds_are_unique_and_match_design(self):
		kinds = [cls.KIND for cls in KINDS]
		self.assertEqual(len(set(kinds)), len(kinds))
		for cls, kind in KINDS.items():
			self.assertEqual(cls.KIND, kind)
			self.assertTrue(issubclass(cls, ProviderError))

	def test_str_of_error_is_code_not_detail(self):
		error = exc.ProviderAuthError("SECRET-DETAIL")
		self.assertEqual(str(error), "auth")
		self.assertEqual(error.detail, "SECRET-DETAIL")
