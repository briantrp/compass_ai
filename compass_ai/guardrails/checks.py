"""Check digit rules. They keep ordinary ERP numbers from being taken for identifiers."""

from __future__ import annotations

from typing import Final

# country code and length of its IBAN
_IBAN_TABLE: Final = (
	"AD24 AE23 AL28 AT20 AZ28 BA20 BE16 BG22 BH22 BR29 BY28 CH21 CR22 CY28 CZ24 DE22 DK18 DO28 "
	"EE20 EG29 ES24 FI18 FO18 FR27 GB22 GE22 GI23 GL18 GR27 GT28 HR21 HU28 IE22 IL23 IQ23 IS26 "
	"IT27 JO30 KW30 KZ20 LB28 LC32 LI21 LT20 LU20 LV21 MC27 MD24 ME22 MK19 MR27 MT31 MU30 NL18 "
	"NO15 PK24 PL28 PS29 PT25 QA29 RO24 RS22 SA24 SC31 SE24 SI19 SK24 SM27 TN24 TR26 UA29 VA22 "
	"VG24 XK20 "
)
IBAN_LENGTHS: Final = {entry[:2]: int(entry[2:]) for entry in _IBAN_TABLE.split()}


def luhn_ok(digits: str) -> bool:
	total = 0
	for i, char in enumerate(reversed(digits)):
		value = int(char) * (2 if i % 2 else 1)
		total += value - 9 if value > 9 else value
	return total % 10 == 0


def card_ok(digits: str) -> bool:
	"""Known issuer prefix, matching length and Luhn. 13 digit numbers are left out: they are barcodes."""
	size = len(digits)
	two, four = int(digits[:2]), int(digits[:4])
	issuer = (
		(digits[0] == "4" and size in (16, 19))
		or ((51 <= two <= 55 or 2221 <= four <= 2720) and size == 16)
		or (two in (34, 37) and size == 15)
		or ((two in (36, 38) or 300 <= int(digits[:3]) <= 305) and size == 14)
		or (two == 35 and size == 16)
		or ((four == 6011 or two in (62, 65)) and 16 <= size <= 19)
	)
	return issuer and luhn_ok(digits)


def ahv_ok(digits: str) -> bool:
	"""Swiss AHV number: 13 digits, country prefix 756, EAN-13 check digit."""
	if len(digits) != 13 or not digits.startswith("756"):
		return False
	total = sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(digits[:12]))
	return (10 - total % 10) % 10 == int(digits[12])


def iban_ok(compact: str) -> bool:
	if IBAN_LENGTHS.get(compact[:2]) != len(compact) or not compact[2:4].isdigit():
		return False
	moved = compact[4:] + compact[:4]
	return int("".join(str(int(c, 36)) for c in moved)) % 97 == 1
