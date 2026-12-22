"""Inputs chosen to slip past the patterns, or to be taken for a secret although they are none."""

from __future__ import annotations

import time

from frappe.tests import UnitTestCase

from compass_ai.guardrails import redact, redact_data
from compass_ai.guardrails.stream import redact_events
from compass_ai.types import RedactionOptions, StreamEvent

# assembled from pieces so that secret scanners do not take the test data for real keys
BODY = "Ab3dEf6hIj9kLm2nOp5qRs8tUv1wXy4z"
HEX = "0a1b2c3d4e5f60718293a4b5c6d7e8f9"

# text -> the part that must not survive
LEAKS = {
	# vendor formats
	"openrouter sk-" + "or-v1-" + HEX: HEX,
	"stripe hook whsec_" + BODY: BODY,
	"slack app xapp-" + "1-A012BCD3EFG-1234567890-" + HEX: HEX,
	"https://hooks.slack.com/services/" + "T00000000/B00000000/" + BODY[:24]: BODY[:24],
	"telegram 123456789:" + "AA" + BODY + "x": BODY,
	"shopify shpat_" + HEX: HEX,
	"digitalocean dop_v1_" + HEX + HEX: HEX,
	"xai-" + BODY + BODY: BODY,
	"Cookie: sid=" + HEX + HEX[:24] + "; system_user=yes": HEX,
	# key names
	"aws_secret_access_key = wJalrXUtnFEMI/K7MDENG": "wJalrXUtnFEMI",
	"SECRET_KEY=q8w7e6r5t4y3": "q8w7e6r5t4y3",
	'"encryption_key": "Zm9vYmFyYmF6cXV4MTIzNA=="': "Zm9vYmFy",
	"AccountKey=" + BODY + "==;EndpointSuffix=x": BODY,
	"API-Schlüssel: 9f8e7d6c5b4a": "9f8e7d6c5b4a",
	"Api Secret: 9f8e7d6c5b4a": "9f8e7d6c5b4a",
	"redis://:pa@ssw0rd@cache:6379": "ssw0rd",
	# German
	"Passwort: Sommer2026!": "Sommer2026",
	"das Passwort ist Sommer2026!": "Sommer2026",
	"Das Passwort lautet: Winter#77x": "Winter#77x",
	"Mein Kennwort ist jetzt geheim123.": "geheim123",
	"Das Passwort für den SAP Server ist Zr8kQ2mv": "Zr8kQ2mv",
	"Passwort für WLAN: Gast-2026-Zug": "Gast-2026-Zug",
	'das Passwort ist "blauer Elefant"': "blauer Elefant",
	"Das Passwort ist **Abc123!xy**": "Abc123!xy",
	"PW: hunter2024": "hunter2024",
	"| Passwort | geheim123 |": "geheim123",
	# French, Italian, English
	"le mot de passe est Soleil2026": "Soleil2026",
	"Mot de passe : Soleil2026": "Soleil2026",
	"mot de passe: Soleil2026": "Soleil2026",
	"la password è Estate2026": "Estate2026",
	"La password è: Estate2026": "Estate2026",
	"the password is Tr0ub4dor&3": "Tr0ub4dor",
	"set the password to myS3cret!pw": "myS3cret",
	"clé API : 9f8e7d6c5b4a": "9f8e7d6c5b4a",
	"chiave API: 9f8e7d6c5b4a": "9f8e7d6c5b4a",
	# identifiers
	"AHV 756 9217 0769 85": "9217",
	"AHV 756\u00a09217\u00a00769\u00a085": "9217",
	"AHV-756.9217.0769.85": "9217",
	"756-9217-0769-85": "9217",
	"AHV Nr.756.9217.0769.85": "9217",
	"Karte Nr.4111111111111111": "411111",
	"iban ch9300762011623852957": "762011",
	"iban ch93 0076 2011 6238 5295 7": "6238",
	"gb29 nwbk 6016 1331 9268 19": "1331",
	"CH93-0076-2011-6238-5295-7": "6238",
}
# user and password behind one keyword, and columns below a heading: text -> every part that must go
PAIRS = {
	"Passwort: admin / Zr8kQ2mv": ("Zr8kQ2mv",),
	"Passwort: admin / sommerferien": ("sommerferien",),
	"Passwort: sa / Zr8kQ2mv": ("Zr8kQ2mv",),
	"Benutzer / Passwort: admin / Zr8kQ2mv": ("Zr8kQ2mv",),
	"User/Password = admin /Zr8kQ2mv": ("Zr8kQ2mv",),
	"password: admin/ Zr8kQ2mv": ("Zr8kQ2mv",),
	"**Passwort:** `admin` / `Zr8kQ2mv`": ("Zr8kQ2mv",),
	'Passwort: "admin" / "blauer Elefant"': ("blauer", "Elefant"),
	"Passwort: Vera Beispiel / Zr8kQ2mv": ("Zr8kQ2mv",),
	"Passwort: admin / Zr8kQ2mv / Yq7mWx3t": ("Zr8kQ2mv", "Yq7mWx3t"),
	"Passwort für WLAN: gast / Zr8kQ2mv": ("Zr8kQ2mv",),
	"das Passwort ist admin / Zr8kQ2mv": ("Zr8kQ2mv",),
	"mot de passe : admin / Zr8kQ2mv": ("Zr8kQ2mv",),
	"| Passwort | admin / Zr8kQ2mv |": ("Zr8kQ2mv",),
}
_FILLER = "".join(f"| user{i} | Rolle {i} | - |\n" for i in range(40))
TABLES = {
	"| User | Password |\n|---|---|\n| admin | Zr8kQ2mv |\n| guest | Yq7mWx3t |": ("Zr8kQ2mv", "Yq7mWx3t"),
	"| Passwort | User |\n| :--- | --- |\n| **Zr8kQ2mv** | admin |": ("Zr8kQ2mv",),
	"User | WLAN-Passwort (neu)\nadmin | Zr8kQ2mv\n | Yq7mWx3t": ("Zr8kQ2mv", "Yq7mWx3t"),
	"| Benutzer / Passwort | Ort |\n|---|---|\n| admin / Zr8kQ2mv | Bern |": ("Zr8kQ2mv",),
	"+---+---+\n| User | Kennwort |\n+---+---+\n| a | Zr8kQ2mv |\n+---+---+\n| b | Yq7mWx3t |": (
		"Zr8kQ2mv",
		"Yq7mWx3t",
	),
	" user | password \n------+----------\n root | Zr8kQ2mv": ("Zr8kQ2mv",),
	"| Name | Altes Passwort | Neues Passwort |\n|---|---|---|\n| a | Zr8kQ2mv | Yq7mWx3t |": (
		"Zr8kQ2mv",
		"Yq7mWx3t",
	),
	"| a\\|b | Passwort |\n|---|---|\n| c\\|d | Zr8\\|kQ2mv |": ("Zr8", "kQ2mv"),
	"user,password,city\nadmin,Zr8kQ2mv,Bern\nguest,Yq7mWx3t,Basel": ("Zr8kQ2mv", "Yq7mWx3t"),
	'"user","password"\r\n"Beispiel, Vera","Zr8,kQ2mv"\r\n': ("Zr8", "kQ2mv"),
	"Passwort;Name;Ort\nZr8kQ2mv;Vera Anna Beispiel;Bern": ("Zr8kQ2mv",),
	"Zugang 2026\t\nUser\tMot de passe\nadmin\tZr8kQ2mv": ("Zr8kQ2mv",),
	'user;note;password\na;"zwei\nZeilen";Zr8kQ2mv\nb;x;Yq7mWx3t': ("Yq7mWx3t",),
	# the heading is far away when the value arrives
	f"| User | Rolle | Passwort |\n|---|---|---|\n{_FILLER}| admin | Chef | Zr8kQ2mv |": ("Zr8kQ2mv",),
	f"| {'Eine lange Spalte ' * 20} | Passwort |\n|---|---|\n| admin | Zr8kQ2mv |": ("Zr8kQ2mv",),
}
HARMLESS_TABLES = (
	"| System | Passwort |\n|---|---|\n| ERP | mindestens 12 Zeichen |\n| CRM | 16-stellig |",
	"| User | Password |\n|---|---|\n| admin | required |\n| guest | ******** |\n| x | |",
	"| User | Password |\n|---|---|\n| admin | 31.12.2026 |\n| guest | ACC-SINV-2026-00012 |",
	"| User | Password | Item |\n|---|---|---|\n| admin | - | M8x100 |",
	"| User | Password |\n|---|---|\n| admin | - |\n\n| Item | Code |\n|---|---|\n| Bolt | M8x100 |",
	# the word as a value, not as a heading
	"| Login | Thema |\n|---|---|\n| web01 | Passwort |\n| web02 | M8x100 |",
	f"| User | Rolle | Thema |\n|---|---|---|\n{_FILLER}| a | b | Passwort |\n| c | d | M8x100 |",
	"| Passwort geändert am | Von |\n|---|---|\n| 2026-12-01 | web01 |",
	"| Password length | Host |\n|---|---|\n| 12000 | web01 |",
	"Bitte Passwort ändern, danke\nM8x100, 4 Stück",
	"item,qty\nM8x100,4",
	"user,password\nadmin,\n\nM8x100,M8x120",
	"Passwort: Bitte ändern / Please change M8x100",
	"Password: required / optional",
	"Password: ******** / M8x100",
	"Password policy: 12 characters / ISO27001",
	"Das Passwort ist falsch / abgelaufen.",
	"Lieferung / Rechnung: M8x100 / M8x120",
	"Passwort:\nBenutzername: admin / web01",
)
HARMLESS = (
	"ACC-SINV-2026-00012",
	"PUR-ORD-2026-00001 / MAT-STE-2026-00917",
	"Token: ACC-SINV-2026-00012",
	"Item sk-schraube-verzinkt-m8x100-din933",
	"Item SK-4000-BLAU-XL",
	"Artikel 756.100.200",
	"+41 44 668 18 00, 079 123 45 67, 0041 79 123 45 67",
	"commit 9fceb02d0ae598e95dc970b74767f19372d61af8",
	"sha256:9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08",
	"550e8400-e29b-41d4-a716-446655440000",
	"Token: Die Anmeldung läuft über ein Zugriffstoken.",
	"Token: see the chapter on authentication for 2 examples",
	"Das Passwort ist falsch!",
	"Das Passwort ist abgelaufen und muss neu gesetzt werden.",
	"Das Passwort ist am 31.12.2026 abgelaufen.",
	"Das Passwort ist 16-stellig.",
	"The password is case-sensitive.",
	"The password is SHA256 hashed.",
	"The password was changed on 2026-12-01.",
	"Le mot de passe est incorrect.",
	"La password è scaduta.",
	"Password: Please enter it again.",
	"Passwort: Bitte beim ersten Login ändern.",
	"Mot de passe : veuillez le saisir.",
	"Passwort:\nBenutzername: admin",
	"password = frappe.get_password('x')",
	"password=${DB_PASSWORD}",
	"password: {{ password }}",
	"api_key: string",
	"PWD=/home/frappe/bench",
	"| Password | Role |",
	"Passwort: wird per SMS versendet",
	"Passwort: (leer)",
	"Passwort: -----",
	"password: Mandatory",
	"Password reset ticket: ACC-SINV-2026-00012",
)
# patterns that would go quadratic or worse show up here
LONG = (
	"a" * 200_000,
	"1" * 200_000,
	"1111 " * 40_000,
	"passwort " * 20_000,
	"passwort" + " " * 200_000,
	"password: " + "." * 200_000,
	"eyJ" * 60_000,
	"-eyJaaaaaaaaaa." * 10_000,
	"sk-" + "a-" * 100_000,
	"CH93 " * 40_000,
	"a://" * 50_000,
	"x:" + "@" * 200_000,
	"https://u:" * 20_000,
	"-----BEGIN PRIVATE KEY-----\n" + "A" * 200_000,
	"passwort: a / " * 15_000,
	"passwort: " + "a / " * 50_000,
	"passwort: " + "a/" * 100_000,
	"passwort: " + "a " * 100_000,
	'passwort: "a" / "' * 12_000,
	"| passwort " * 20_000,
	"passwort | b\n" * 15_000,
	"passwort,b\n" + 'a,"' * 60_000,
	"passwort;b\n" + "a1b2;c\n" * 25_000,
	"|" * 200_000,
	"passwort|\n" + "|" * 200_000,
	"passwort|\n" + "-" * 200_000 + "x|",
	"passwort\t" + "passwort_" * 20_000 + "\nx\ty",
)


def streamed(text: str, size: int) -> str:
	events = [StreamEvent("text", text=text[i : i + size]) for i in range(0, len(text), size)]
	return "".join(e.text for e in redact_events(events, RedactionOptions()))


class TestAdversarial(UnitTestCase):
	def test_no_leak(self):
		for text, secret in LEAKS.items():
			with self.subTest(text):
				self.assertNotIn(secret, redact(text).text)

	def test_no_leak_in_a_stream(self):
		for sample, secret in LEAKS.items():
			text = f"Here it is: {sample} and more words follow after it."
			for size in (1, 3, 5, 11):
				with self.subTest(sample=sample, size=size):
					out = streamed(text, size)
					self.assertNotIn(secret, out)
					self.assertEqual(out, redact(text).text)

	def test_no_false_positives(self):
		for text in HARMLESS:
			with self.subTest(text):
				self.assertEqual(redact(text).text, text)
				self.assertEqual(streamed(f"{text} and more.", 3), f"{text} and more.")

	def test_no_leak_in_pairs_and_columns(self):
		for text, secrets in (PAIRS | TABLES).items():
			whole = redact(text).text
			for size in (0, 1, 3, 5, 11, 64):
				with self.subTest(text=text[:80], size=size):
					out = streamed(text, size) if size else whole
					for secret in secrets:
						self.assertNotIn(secret, out)
					self.assertEqual(out, whole)

	def test_only_the_password_column_changes(self):
		done = redact("| User | Password | Item |\n|---|---|---|\n| web01 | Zr8kQ2mv | M8x100 |").text
		self.assertTrue(done.endswith("| web01 | [redacted: password or secret] | M8x100 |"), done)
		self.assertEqual(redact(done).text, done)

	def test_no_false_positives_in_tables_and_pairs(self):
		for text in HARMLESS_TABLES:
			for size in (0, 1, 3, 11):
				with self.subTest(text=text[:80], size=size):
					self.assertEqual(streamed(text, size) if size else redact(text).text, text)

	def test_no_part_of_a_column_value_is_ever_released(self):
		released = ""
		text = "password;name;city\nZr8kQ2mv;Vera Anna Beispiel;Bern\n\nDone."
		for event in redact_events([StreamEvent("text", text=c) for c in text], RedactionOptions()):
			released += event.text
			self.assertNotIn("Zr8", released)
		self.assertTrue(released.endswith("Bern\n\nDone."), released)

	def test_text_after_a_table_is_not_held_until_the_end(self):
		text = "| User | Password |\n|---|---|\n| a | Zr8kQ2mv |\n\n" + "The invoice is overdue. " * 10
		events = [StreamEvent("text", text=text[i : i + 4]) for i in range(0, len(text), 4)]
		self.assertGreater(len(list(redact_events(events, RedactionOptions()))), 30)

	def test_data_keys(self):
		data = redact_data({"api_secret": "9f8e7d6c5b4a", "encryption_key": "Zm9vYmFyYmF6"})
		self.assertEqual(set(data.values()), {"[redacted: password or secret]"})

	def test_long_input_is_fast(self):
		for text in LONG:
			with self.subTest(text[:30]):
				start = time.perf_counter()
				redact(text)
				self.assertLess(time.perf_counter() - start, 2.0)

	def test_long_stream_is_fast(self):
		text = "The invoice 4711 of CH93 and token: none. " * 500
		start = time.perf_counter()
		streamed(text, 4)
		streamed("x" * 20_000, 4)  # one word without a break is held back as a whole
		self.assertLess(time.perf_counter() - start, 10.0)

	def test_long_table_stream_is_fast(self):
		start = time.process_time()
		streamed("| User | Password |\n|---|---|\n" + "| web01 | Zr8kQ2mv |\n" * 1000, 4)
		streamed("user,password\n" + "a, b, " * 1500, 4)  # one row without an end
		self.assertLess(time.process_time() - start, 10.0)
