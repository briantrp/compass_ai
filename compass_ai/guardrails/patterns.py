"""What is looked for. Every pattern is narrow on purpose: a false hit damages real ERP data.

A pattern with a group `v` redacts only that group, so the reader still sees what kind of line it was."""

from __future__ import annotations

import re
from typing import Final

API_KEY: Final = "API key or token"
PRIVATE_KEY: Final = "private key"
PASSWORD: Final = "password or secret"  # noqa: S105 (label of a finding)
AHV: Final = "AHV number"
CARD: Final = "card number"
IBAN: Final = "IBAN"

_KEY_HEAD = r"-----BEGIN [A-Z0-9 ]{0,30}PRIVATE KEY(?: BLOCK)?-----"
_KEY_END = r"-----END [A-Z0-9 ]{0,30}PRIVATE KEY(?: BLOCK)?-----"
# without an end line (cut off text) only the key material after the head goes, not the rest of the text
_KEY_BODY = r"(?:(?:\\[rn]|\s)*(?:[A-Za-z0-9+/=]{16,}|(?:Proc-Type|DEK-Info|Version|Comment):[^\n\\]*))*"
KEY_BLOCK: Final = re.compile(rf"{_KEY_HEAD}(?:[\s\S]{{0,20000}}?{_KEY_END}|{_KEY_BODY})")
KEY_HEAD: Final = re.compile(_KEY_HEAD)
KEY_END: Final = re.compile(_KEY_END)

_VENDOR = (
	# OpenAI, Anthropic, OpenRouter: the unbroken run keeps slugs like "sk-schraube-verzinkt-m8" out
	r"sk-(?=[A-Za-z0-9_-]{0,200}?[A-Za-z0-9]{16})[A-Za-z0-9_-]{20,}",
	r"whsec_[A-Za-z0-9]{24,}",  # Stripe webhooks
	r"xapp-\d-[A-Za-z0-9-]{10,}",
	r"(?:xai|pplx)-[A-Za-z0-9]{32,}",
	r"r8_[A-Za-z0-9]{30,}",
	r"dop_v1_[a-f0-9]{64}",
	r"shp(?:at|ss|ca|pa)_[a-fA-F0-9]{32}",
	r"pypi-Ag[A-Za-z0-9_-]{50,}",
	r"\d{8,10}:AA[A-Za-z0-9_-]{32,}",  # Telegram bot
	r"(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}",  # Stripe
	r"gh[pousr]_[A-Za-z0-9]{30,}",
	r"github_pat_[A-Za-z0-9_]{22,}",
	r"glpat-[A-Za-z0-9_-]{20,}",
	r"xox[abeoprs]-[A-Za-z0-9-]{10,}",
	r"(?:AKIA|ASIA)[0-9A-Z]{16}(?![A-Za-z0-9])",
	r"AIza[0-9A-Za-z_-]{35}",
	r"ya29\.[0-9A-Za-z_-]{30,}",
	r"(?:hf|gsk)_[A-Za-z0-9]{30,}",
	r"npm_[A-Za-z0-9]{36}",
	r"SG\.[A-Za-z0-9_-]{22}\.[A-Za-z0-9_-]{43}",
	r"eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{8,}",  # JWT
)
VENDOR_TOKEN: Final = re.compile(rf"(?<![A-Za-z0-9_-])(?:{'|'.join(_VENDOR)})")

# a digit is required so that "bearer responsibilities" stays
BEARER: Final = re.compile(r"(?i)\bbearer[ \t]+(?P<v>(?=[A-Za-z._~+/=-]{0,200}\d)[A-Za-z0-9._~+/=-]{16,})")
AUTH_HEADER: Final = re.compile(
	r"(?i)\bauthorization\\?[\"']?[ \t]*[:=][ \t]*\\?[\"']?(?:basic|token)[ \t]+(?P<v>[A-Za-z0-9._:+/=-]{8,})"
)
# up to the last "@" before the path: a password may contain "@" itself
URL_PASSWORD: Final = re.compile(r"\b[a-z][a-z0-9+.-]{1,20}://[^\s/:@\"']{0,80}:(?P<v>[^\s/\"'\[]{3,200})@")
WEBHOOK_URL: Final = re.compile(r"(?i)hooks\.slack\.com/services/(?P<v>[A-Za-z0-9/]{20,})")
# the Frappe session cookie
SESSION_ID: Final = re.compile(r"\bsid=(?P<v>[a-f0-9]{32,})")

STRONG: Final = (
	r"(?:password|passwd|pwd|passwort|kennwort|passphrase|mot de passe|client[_-]?secret"
	r"|secret[_-]?(?:access[_-]?)?key|api[_ -]?(?:key|secret|schlüssel)|private[_-]?key"
	r"|cl[ée] api|chiave api|(?:encryption|account)[_-]?key|access[_-]key|(?:access|auth|refresh)[_-]?token)"
)
_WEAK = r"(?:secret|token)"  # common words: the value must also look like a secret
# keyword, optional closing quote or Markdown marks, then ":" or "=". Prose ("the password is") is left alone.
SEP: Final = r"(?:\\?[\"'])?[*`]{0,3}[ \t]{0,4}(?:=>|:=|[:=])[*`]{0,3}\s{0,4}"
_NOT_A_VALUE = r"(?!\[redacted|\*{3}|<|(?:null|none|true|false|required|optional)\b)"
# unquoted only: words that start a sentence, type names, references to a value and the next label
NOT_PROSE: Final = (
	r"(?!(?:please|bitte|veuillez|siehe|see|voir|vedi|minimum|mindestens|string|str|not|nicht|the|der|die"
	r"|das|le|la|il|your|ihr|votre|enter|reset|forgot|invalid|incorrect|falsch|expired|abgelaufen"
	r"|vergessen|ändern|change|wird|werden|wurde|mandatory)(?![\w!@#$%&*+=?-])"
	# masked or left empty
	r"|[-_.•]{3,}(?![^\s\"',;])|\([^\W\d]{1,20}\)"
	r"|\$\{?[A-Z_]{3,80}\}?(?![^\s\"',;])|\{\{|[a-z]{1,40}(?:[._][a-z]{1,40}){1,5}\("
	r"|/[\w.-]{1,60}/|[^\W\d]{1,40}:(?!\S))"
)
# "Token: ACC-SINV-2026-00012" and "secret: 31.12.2026" are not secrets
_NOT_A_DOCUMENT = r"(?!(?:(?:[A-Z]{1,6}-){1,4}\d{4}-\d{3,}|\d{1,2}\.\d{1,2}\.\d{4})(?![\w-]))"


def _assignment(words: str, value_rule: str) -> tuple[re.Pattern[str], re.Pattern[str]]:
	quoted = rf"(?i){words}{SEP}\\?(?P<q>[\"']){_NOT_A_VALUE}(?P<v>{value_rule}(?:(?!(?P=q))[^\n\\]){{3,200}})(?=\\?(?P=q))"
	bare = (
		rf"(?i){words}{SEP}{_NOT_A_VALUE}{NOT_PROSE}(?P<v>{value_rule}[^\s\"'<>\\]{{3,}}[^\s\"'<>\\.,;)}}\]])"
	)
	return re.compile(quoted), re.compile(bare)


ASSIGNMENTS: Final = (
	*_assignment(STRONG, ""),
	*_assignment(_WEAK, _NOT_A_DOCUMENT + r"(?=[^\s\"']{0,200}\d)(?=[^\s\"']{8})"),
)
# a quoted value that is still being written: the stream must keep the keyword until the quote closes
OPEN_QUOTE: Final = re.compile(rf"(?i)(?:{STRONG}|{_WEAK}){SEP}\\?([\"'])(?:(?!\1)[^\n]){{0,200}}\Z")

_NUMBER_START = r"(?<!\w)(?<!\d[.,-])"
AHV_NUMBER: Final = re.compile(
	rf"{_NUMBER_START}756([. \u00a0\u202f-]?)\d{{4}}\1\d{{4}}\1\d{{2}}(?![\w-]|\.\d)"
)
# compact, or groups of four (Amex and Diners: 4-6-5 and 4-6-4) with one kind of separator
CARD_NUMBER: Final = re.compile(
	rf"{_NUMBER_START}(?<![+-])(?:\d{{14,19}}|\d{{4}}([ \u00a0-])\d{{4}}\1\d{{4}}\1\d{{4}}(?:\1\d{{3}})?"
	r"|\d{4}([ \u00a0-])\d{6}\2\d{4,5})(?![\w-]|\.\d)"
)
IBAN_HEAD: Final = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]{2}\d{2}")
