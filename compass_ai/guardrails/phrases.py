"""Passwords written without "=": in a sentence ("das Passwort ist x"), after a few more words
("Passwort für WLAN: x"), in a table cell or after a user name ("Passwort: admin / x"). Only the value
is redacted."""

from __future__ import annotations

import re
from typing import Final

from compass_ai.guardrails.patterns import NOT_PROSE, SEP, STRONG

_WORDS = r"(?:passwords?|passwort|passwörter|kennwort|passphrase|mots? de passe|(?<![a-z])pw(?![a-z]))"
# a few words in between, never across the end of a sentence or another ":"
_GAP = r"(?:[ \t]{1,4}[^\s:=.!?|\"']{1,30}){0,4}?"
_VERB = r"(?:ist|sind|lautet|lauten|heisst|heißt|war|is|are|was|to|auf|est|è|é|e'|sarà)(?![\w'])"
_LINK = (
	rf"(?:{_GAP}(?:[ \t]{{1,4}}{_VERB}[ \t]{{0,4}}:?|[ \t]{{0,2}}:)|[*`]{{0,3}}[ \t]{{0,4}}\|)"
	r"(?:\s{1,4}(?:jetzt|neu|nun|now|maintenant|ora|adesso))?\s{0,4}[*`]{0,3}"
)
# counts, dates, hash names and links that follow "is" without being the password
_NOT_A_VALUE = (
	r"(?!\[redacted|https?://|(?:sha|md)-?\d|2fa\b"
	r"|\d{1,4}(?:[.-]\d{1,2}[.-]\d{1,4}|-[^\W\d]{2,20})(?![\w!@#$%&*+=?])"
	r"|(?-i:(?:[A-Z]{1,6}-){1,4})\d{4}-\d{3,}(?![\w-])"
	r"|[a-z]{1,40}(?:[._][a-z]{1,40}){1,5}\(|\$\{?[A-Z_]{3}|\{\{)"
)
# a digit, a capital inside the word or a symbol followed by more: "falsch!" and "scaduta." stay
_LOOKS_SECRET = r"(?=[^\s\"'|]{0,100}?(?:\d|(?-i:[a-z][A-Z])|[!@#$%^&*+=?~§](?=[^\s.,;:!?*`|\"'])))"  # noqa: S105 (a lookahead, not a password)

_VALUE = rf"{_NOT_A_VALUE}{_LOOKS_SECRET}(?P<v>[^\s\"'<>\\|]{{3,200}}[^\s\"'<>\\|.,;:)}}\]?*`])"

PROSE: Final = re.compile(rf"(?i){_WORDS}{_LINK}{_VALUE}")
# quotes mark the value, so it needs no other sign of being a secret
QUOTED: Final = re.compile(
	rf"(?i){_WORDS}{_LINK}(?P<q>[\"'«„“])(?!\[redacted)(?P<v>[^\n\"'»“”]{{3,100}})(?=[\"'»“”])"
)
OPEN_QUOTE: Final = re.compile(rf"(?i){_WORDS}{_LINK}[\"'«„“][^\n\"'»“”]{{0,100}}\Z")

# "admin / x": a slash with a space on at least one side. Without spaces it is one value.
_SLASH = r"(?:[ \t]{1,4}/[ \t]{0,4}|/[ \t]{1,4})"
_EMPTY = r"(?!\*{3}|<|(?:null|none|true|false|required|optional)\b)"
_FIRST = rf"{_EMPTY}{NOT_PROSE}(?:\"[^\"\n]{{1,64}}\"|'[^'\n]{{1,64}}'|[^\s\"'<>|]{{1,64}})"
# a first and last name, but not "12 characters"
_NAME = rf"{_EMPTY}{NOT_PROSE}(?!\d{{1,3}}[ \t])[^\s\"'<>|,;:]{{1,64}}(?:[ \t]{{1,2}}[^\s\"'<>|,;:/]{{1,64}}){{1,2}}"
_LABEL = r"(?!(?:user(?:name)?|benutzer(?:name)?|login|server|host|url|e-?mail|port|role|rolle)(?![\w!@#$%&*+=?-]))"
_QUOTED_NEXT = r"(?P<q>[\"'])(?!\[redacted)(?P<qv>[^\n\"']{3,100})(?=(?P=q))"
# (what stands before the first slash, every further value). After "password:" a plain word counts too.
PAIRS: Final = (
	(
		re.compile(rf"(?i){STRONG}{SEP}(?=[^\s/]{{4}}){_FIRST}(?={_SLASH})"),
		re.compile(
			rf"(?i){_SLASH}[*`]{{0,3}}(?:{_QUOTED_NEXT}[\"']|{_EMPTY}(?!\[redacted){NOT_PROSE}{_LABEL}{_NOT_A_VALUE}"
			r"(?P<v>[^\s\"'<>\\|]{3,200}[^\s\"'<>\\|.,;:)}\]?*`]))[*`]{0,3}"
		),
	),
	(
		re.compile(rf"(?i)(?:(?:{STRONG}{SEP}|{_WORDS}{_LINK}){_FIRST}|{STRONG}{SEP}{_NAME})(?={_SLASH})"),
		re.compile(rf"(?i){_SLASH}[*`]{{0,3}}(?:{_QUOTED_NEXT}[\"']|{_VALUE})[*`]{{0,3}}"),
	),
)
OPEN_PAIR: Final = re.compile(
	rf"(?i)(?:{STRONG}{SEP}|{_WORDS}{_LINK})(?:{_FIRST}|{_NAME}){_SLASH}[*`]{{0,3}}[\"'][^\n\"']{{0,100}}\Z"
)

# cheap checks, so that texts without a pair do not pay for the patterns above
HAS_PAIR: Final = re.compile(r"[ \t]/|/[ \t]")
HAS_WORD: Final = re.compile(rf"(?i){STRONG}|{_WORDS}")

# below a heading the column says what it is, so quotes and a symbol at the end are part of the value
COLUMN_WORDS: Final = rf"(?:{_WORDS}|passwd|pwd)"
COLUMN_VALUE: Final = re.compile(
	rf"(?i)(?<![^\s\"*`]){_NOT_A_VALUE}(?=[^\s]{{0,200}}?(?:\d|(?-i:[a-z][A-Z])|[!@#$%^&+=~§]))"
	r"(?P<v>[^\s\"*`][^\s]{2,}[^\s\"*`])"
)
