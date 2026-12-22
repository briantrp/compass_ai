from __future__ import annotations

import json

from frappe.tests import UnitTestCase

from compass_ai.guardrails import RedactionOptions, redact, redact_data, redact_messages
from compass_ai.guardrails.checks import ahv_ok, card_ok, iban_ok, luhn_ok
from compass_ai.types import ChatMessage, ToolCall

# assembled from pieces so that secret scanners do not take the test data for real keys
BODY = "Ab3dEf6hIj9kLm2nOp5qRs8tUv1wXy4z"
JWT = "eyJ" + "hbGciOiJIUzI1NiJ9" + ".eyJ" + "zdWIiOiIxMjMifQ" + ".dozjgNryP4J3jVmNHl0w5N"
PEM = (
	"-----BEGIN RSA PRIVATE "
	+ "KEY-----\nMIIEowIBAAKCAQEA0Z3VS5JJcds3\nxfngygSm8aSrlFbl\n-----END RSA PRIVATE "
	+ "KEY-----"
)
SECRETS = {
	"openai": "sk-" + "proj-" + BODY,
	"anthropic": "sk-" + "ant-api03-" + BODY,
	"github": "ghp_" + BODY + "1234",
	"gitlab": "glpat-" + BODY[:20],
	"slack": "xox" + "b-1234567890-abcdefghij",
	"aws": "AKIA" + "IOSFODNN7EXAMPLE",
	"google": "AIza" + BODY + "abc",
	"stripe": "sk_" + "live_" + BODY,
	"jwt": JWT,
	"pem": PEM,
}
ASSIGNMENTS = {
	"password: Sommer2026!": "Sommer2026!",
	"Passwort = geheim123": "geheim123",
	"DB_PASSWORD=pa;ss&w0rd": "pa;ss&w0rd",
	'{"password": "correct horse battery"}': "correct horse battery",
	"**Kennwort:** Winter.77": "Winter.77",
	"client_secret=abc123def456": "abc123def456",
	"api_key: 9f8e7d6c5b4a": "9f8e7d6c5b4a",
	"token: 1a2b3c4d5e6f7a8b": "1a2b3c4d5e6f7a8b",
	"Authorization: Bearer opaque0123456789abcdef": "opaque0123456789abcdef",
	"Authorization: token 0a1b2c3d:4e5f6a7b": "0a1b2c3d:4e5f6a7b",
	"postgres://erp:s3cretpw@db.local/x": "s3cretpw",
}
IDENTIFIERS = (
	"756.9217.0769.85",
	"7569217076985",
	"4111 1111 1111 1111",
	"5500-0000-0000-0004",
	"378282246310005",
	"3782 822463 10005",
	"CH93 0076 2011 6238 5295 7",
	"CH9300762011623852957",
	"DE89370400440532013000",
	"GB29 NWBK 6016 1331 9268 19",
)
HARMLESS = (
	"ACC-SINV-2026-00012",
	"SAL-ORD-2026-000004111111111111",
	"MAT-DN-2026-00044",
	"+41 44 668 18 00",
	"0041446681800",
	"9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
	"5d41402abc4b2a76b9719d911017c592",
	"a3f9c2b1e4",
	"4006381333931",  # EAN with a valid Luhn digit by chance
	"4111 1111 1111 1112",  # wrong check digit
	"756.9217.0769.84",  # wrong check digit
	"CH94 0076 2011 6238 5295 7",  # wrong check digits
	"1234567812345670",  # Luhn valid, no card issuer
	"Total 41111111111111.11 CHF",
	"The password is required.",
	"Password: ********",
	"Password policy: 12 characters",
	"token: required",
	"tokens_in: 15000000",
	"Secret: Santa",
	"The bearer responsibilities are listed",
	"task-management-for-the-whole-company",
	"max.muster@example.com, Max Muster",
	"https://erp.example.com:8000/app/sales-invoice",
)


class TestRedact(UnitTestCase):
	def test_vendor_keys_and_private_keys(self):
		for name, secret in SECRETS.items():
			with self.subTest(name):
				done = redact(f"before {secret} after")
				self.assertTrue(done.text.startswith("before [redacted: "), done.text)
				self.assertTrue(done.text.endswith("] after"), done.text)

	def test_assignments_lose_only_the_value(self):
		for line, secret in ASSIGNMENTS.items():
			with self.subTest(line):
				done = redact(line)
				self.assertNotIn(secret, done.text)
				self.assertIn("[redacted: ", done.text)

	def test_json_stays_json(self):
		raw = json.dumps({"password": "hunter22", "note": PEM, "n": 1})
		self.assertEqual(json.loads(redact(raw).text)["n"], 1)

	def test_cut_off_private_key_keeps_the_following_text(self):
		done = redact(PEM.split("-----END")[0] + "\n\nQuestion: what is this?")
		self.assertNotIn("MIIEow", done.text)
		self.assertIn("Question: what is this?", done.text)

	def test_identifiers(self):
		for value in IDENTIFIERS:
			with self.subTest(value):
				done = redact(f"Nr. {value}, ok")
				self.assertEqual(done.text.count("[redacted: "), 1, done.text)
				self.assertTrue(done.text.endswith(", ok"), done.text)

	def test_a_word_after_an_iban_is_kept(self):
		done = redact("CH93 0076 2011 6238 5295 7 BANK AG")
		self.assertEqual(done.text, "[redacted: IBAN] BANK AG")

	def test_no_false_positives(self):
		for value in HARMLESS:
			with self.subTest(value):
				self.assertEqual(redact(value).text, value)

	def test_switches_cover_cards_and_ibans_only(self):
		text = "4111111111111111 CH9300762011623852957 756.9217.0769.85 password=abcd1234"
		done = redact(text, RedactionOptions(cards=False, ibans=False))
		self.assertIn("4111111111111111", done.text)
		self.assertIn("CH9300762011623852957", done.text)
		self.assertNotIn("9217", done.text)
		self.assertNotIn("abcd1234", done.text)

	def test_twice_is_the_same(self):
		once = redact(" ".join([*SECRETS.values(), *ASSIGNMENTS, *IDENTIFIERS])).text
		self.assertEqual(redact(once).text, once)

	def test_data_and_messages(self):
		data = redact_data({"Password": "abcd1234", "rows": [["CH9300762011623852957"]], "n": 3})
		self.assertEqual(
			data, {"Password": "[redacted: password or secret]", "rows": [["[redacted: IBAN]"]], "n": 3}
		)
		call = ToolCall("call_1", "search", json.dumps({"text": SECRETS["aws"]}))
		out, kinds = redact_messages([ChatMessage("assistant", SECRETS["jwt"], tool_calls=(call,))])
		self.assertNotIn("AKIA", out[0].tool_calls[0].arguments)
		self.assertNotIn("eyJ", out[0].content)
		self.assertEqual(kinds, {"API key or token"})

	def test_check_digits(self):
		self.assertTrue(luhn_ok("79927398713"))
		self.assertTrue(card_ok("4111111111111111"))
		self.assertTrue(ahv_ok("7569217076985"))
		self.assertFalse(iban_ok("XX00123"))
