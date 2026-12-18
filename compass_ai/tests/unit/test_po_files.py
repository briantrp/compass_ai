from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from babel.messages.extract import extract_from_dir
from babel.messages.pofile import read_po
from frappe.gettext.translate import PYTHON_KEYWORDS
from frappe.tests import UnitTestCase

ROOT = Path(__file__).resolve().parents[3]
LOCALE_DIR = ROOT / "compass_ai" / "locale"
LOCALES = ("de", "fr", "it")
PLACEHOLDER = re.compile(r"\{\w*\}")
# Same rule as scripts/extract-vue-strings.mjs: a plain string literal as first argument.
JS_CALL = re.compile(r"(?<![\w$.])__\(\s*([\"'])((?:\\.|(?!\1)[^\\\n])*)\1\s*[,)]")
PYTHON_SKIP_DIRS = {"tests", "locale", "node_modules", "dist", "frontend"}


def _read(name: str):
	with open(LOCALE_DIR / name, "rb") as handle:
		return read_po(handle)


def _messages(catalog) -> list:
	return [message for message in catalog if message.id]


def _python_msgids() -> set[str]:
	def keep(dirpath: str) -> bool:
		return Path(dirpath).name not in PYTHON_SKIP_DIRS and not Path(dirpath).name.startswith((".", "_"))

	found = extract_from_dir(
		str(ROOT / "compass_ai"),
		[("**.py", "python")],
		keywords=PYTHON_KEYWORDS,
		directory_filter=keep,
	)
	return {message for _file, _line, message, _comments, _context in found if isinstance(message, str)}


def _js_msgids() -> set[str]:
	found: set[str] = set()
	sources = [
		*(ROOT / "frontend" / "src").rglob("*.vue"),
		*(ROOT / "frontend" / "src").rglob("*.ts"),
		*(ROOT / "compass_ai" / "public" / "js").rglob("*.js"),
	]
	for path in sources:
		if "node_modules" in path.parts:
			continue
		for match in JS_CALL.finditer(path.read_text(encoding="utf-8")):
			found.add(match.group(2).replace("\\'", "'").replace('\\"', '"').replace("\\n", "\n"))
	return found


def _may_stay_identical(msgid: str) -> bool:
	# Product and DocType names, markup and single technical words are the same in every language.
	return msgid.startswith(("Compass", "<")) or " " not in msgid.strip()


class TestPoFiles(UnitTestCase):
	def test_po_complete(self):
		template_ids = {message.id for message in _messages(_read("main.pot"))}
		for locale in LOCALES:
			with self.subTest(locale=locale):
				messages = _messages(_read(f"{locale}.po"))
				self.assertEqual({message.id for message in messages}, template_ids)
				for message in messages:
					self.assertTrue(str(message.string).strip(), f"{locale}: empty msgstr for {message.id!r}")
					self.assertNotIn("fuzzy", message.flags, f"{locale}: fuzzy {message.id!r}")

	def test_po_placeholders(self):
		for locale in LOCALES:
			with self.subTest(locale=locale):
				for message in _messages(_read(f"{locale}.po")):
					self.assertEqual(
						Counter(PLACEHOLDER.findall(message.id)),
						Counter(PLACEHOLDER.findall(str(message.string))),
						f"{locale}: placeholders differ for {message.id!r}",
					)

	def test_po_keeps_markup_and_tool_keys(self):
		angle = re.compile(r"<[^<>]+>")
		for locale in LOCALES:
			with self.subTest(locale=locale):
				for message in _messages(_read(f"{locale}.po")):
					self.assertEqual(
						Counter(angle.findall(message.id)),
						Counter(angle.findall(str(message.string))),
						f"{locale}: markup differs for {message.id!r}",
					)

	def test_de_swiss_spelling(self):
		self.assertNotIn("\u00df", (LOCALE_DIR / "de.po").read_text(encoding="utf-8"))

	def test_no_dashes(self):
		for locale in LOCALES:
			with self.subTest(locale=locale):
				for message in _messages(_read(f"{locale}.po")):
					self.assertFalse(
						set(str(message.string)) & {"\u2013", "\u2014"}, f"{locale}: dash in {message.id!r}"
					)

	def test_translated_not_copied(self):
		# An identical msgstr is usually an English leftover in a localised UI.
		for locale in LOCALES:
			with self.subTest(locale=locale):
				for message in _messages(_read(f"{locale}.po")):
					if message.string == message.id:
						self.assertTrue(
							_may_stay_identical(message.id), f"{locale}: untranslated {message.id!r}"
						)

	def test_pot_covers_sources(self):
		template_ids = {message.id for message in _messages(_read("main.pot"))}
		self.assertEqual(sorted(_python_msgids() - template_ids), [])
		self.assertEqual(sorted(_js_msgids() - template_ids), [])
