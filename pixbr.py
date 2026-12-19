"""Pix BR Code (EMV QR) parser, validator and generator.

Precision-lane project: correctness under hostile input.
Standard library only. No network, no floats for money (Decimal).
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

GUI = "br.gov.bcb.pix"
TXID_RE = re.compile(r"^[A-Za-z0-9]{1,25}$")
AMOUNT_RE = re.compile(r"^(0|[1-9]\d{0,12})(\.\d{1,2})?$")


class PixError(ValueError):
    """Raised for any malformed payload; message names the failing field."""


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


def _tlv(tag: str, value: str) -> str:
    if len(value) > 99:
        raise PixError(f"field {tag}: value longer than 99 chars")
    return f"{tag}{len(value):02d}{value}"


def _parse_tlv(s: str, ctx: str) -> dict[str, str]:
    out: dict[str, str] = {}
    i = 0
    while i < len(s):
        if i + 4 > len(s):
            raise PixError(f"{ctx}: truncated tag/length at offset {i}")
        tag, ln = s[i:i + 2], s[i + 2:i + 4]
        if not tag.isdigit():
            raise PixError(f"{ctx}: non-numeric tag {tag!r} at offset {i}")
        if not ln.isdigit():
            raise PixError(f"{ctx}: non-numeric length {ln!r} for tag {tag}")
        n = int(ln)
        start, end = i + 4, i + 4 + n
        if end > len(s):
            raise PixError(f"{ctx}: tag {tag} length {n} overruns payload")
        if tag in out:
            raise PixError(f"{ctx}: duplicate tag {tag}")
        out[tag] = s[start:end]
        i = end
    return out


@dataclass
class PixPayload:
    key: str
    name: str
    city: str
    amount: Decimal | None = None
    txid: str = "***"
    description: str | None = None
    dynamic_url: str | None = None
    extra: dict[str, str] = field(default_factory=dict)


def parse(payload: str) -> PixPayload:
    if not isinstance(payload, str) or not payload:
        raise PixError("payload: empty")
    if payload != payload.strip():
        raise PixError("payload: leading/trailing whitespace")
    if any(ord(c) < 0x20 or ord(c) == 0x7F for c in payload):
        raise PixError("payload: control characters")
    # CRC field must be the final 8 chars: 63 04 XXXX
    if len(payload) < 8 or payload[-8:-4] != "6304":
        raise PixError("field 63: CRC field missing or not last")
    given = payload[-4:]
    if not re.fullmatch(r"[0-9A-Fa-f]{4}", given):
        raise PixError("field 63: CRC is not 4 hex digits")
    expected = f"{crc16(payload[:-4].encode('utf-8')):04X}"
    if given.upper() != expected:
        raise PixError(f"field 63: CRC mismatch (got {given.upper()}, want {expected})")

    f = _parse_tlv(payload, "payload")
    for req in ("00", "26", "52", "53", "58", "59", "60", "63"):
        if req not in f:
            raise PixError(f"field {req}: required field missing")
    if f["00"] != "01":
        raise PixError("field 00: payload format indicator must be '01'")
    if f.get("01") not in (None, "11", "12"):
        raise PixError("field 01: point of initiation must be 11 or 12")
    if f["53"] != "986":
        raise PixError("field 53: currency must be 986 (BRL)")
    if f["58"] != "BR":
        raise PixError("field 58: country must be BR")
    if not f["52"].isdigit() or len(f["52"]) != 4:
        raise PixError("field 52: merchant category must be 4 digits")
    name, city = f["59"], f["60"]
    if not (1 <= len(name) <= 25):
        raise PixError("field 59: name must be 1-25 chars")
    if not (1 <= len(city) <= 15):
        raise PixError("field 60: city must be 1-15 chars")

    mai = _parse_tlv(f["26"], "field 26")
    if mai.get("00", "").lower() != GUI:
        raise PixError("field 26/00: GUI must be br.gov.bcb.pix")
    key, url = mai.get("01"), mai.get("25")
    if bool(key) == bool(url):
        raise PixError("field 26: exactly one of Pix key (01) or dynamic URL (25)")
    if url is not None and (len(url) > 77 or "://" in url):
        raise PixError("field 26/25: dynamic URL must omit scheme, max 77 chars")

    amount = None
    if "54" in f:
        if not AMOUNT_RE.match(f["54"]):
            raise PixError(f"field 54: invalid amount {f['54']!r}")
        try:
            amount = Decimal(f["54"])
        except InvalidOperation:
            raise PixError(f"field 54: invalid amount {f['54']!r}") from None
        if amount <= 0:
            raise PixError("field 54: amount must be positive")

    txid = "***"
    if "62" in f:
        add = _parse_tlv(f["62"], "field 62")
        txid = add.get("05", "***")
        if txid != "***" and not TXID_RE.match(txid):
            raise PixError("field 62/05: txid must be 1-25 alphanumeric chars")

    known = {"00", "01", "26", "52", "53", "54", "58", "59", "60", "62", "63"}
    return PixPayload(key=key or "", name=name, city=city, amount=amount,
                      txid=txid, description=mai.get("02"), dynamic_url=url,
                      extra={k: v for k, v in f.items() if k not in known})


def _normalize(s: str, limit: int, what: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^A-Za-z0-9 ]", "", s).strip().upper()
    s = re.sub(r" +", " ", s)
    if not s:
        raise PixError(f"{what}: empty after normalization")
    return s[:limit].rstrip()


def generate(key: str, name: str, city: str, amount: str | Decimal | None = None,
             txid: str = "***", description: str | None = None) -> str:
    if not key or len(key) > 77 or any(c.isspace() for c in key):
        raise PixError("key: must be 1-77 chars without whitespace")
    if txid != "***" and not TXID_RE.match(txid):
        raise PixError("txid: must be 1-25 alphanumeric chars or ***")
    mai = _tlv("00", GUI) + _tlv("01", key)
    if description:
        mai += _tlv("02", description[:72])
    parts = [_tlv("00", "01"), _tlv("26", mai), _tlv("52", "0000"),
             _tlv("53", "986")]
    if amount is not None:
        try:
            amt = Decimal(str(amount))
        except InvalidOperation:
            raise PixError(f"amount: invalid {amount!r}") from None
        if not amt.is_finite() or amt <= 0 or amt != amt.quantize(Decimal("0.01")):
            raise PixError("amount: must be positive with at most 2 decimals")
        parts.append(_tlv("54", f"{amt:.2f}"))
    parts += [_tlv("58", "BR"), _tlv("59", _normalize(name, 25, "name")),
              _tlv("60", _normalize(city, 15, "city")),
              _tlv("62", _tlv("05", txid))]
    body = "".join(parts) + "6304"
    return body + f"{crc16(body.encode('utf-8')):04X}"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="pixbr", description="Parse/validate/generate Pix BR Code payloads")
    sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("parse"); q.add_argument("payload")
    g = sub.add_parser("generate")
    g.add_argument("--key", required=True); g.add_argument("--name", required=True)
    g.add_argument("--city", required=True); g.add_argument("--amount")
    g.add_argument("--txid", default="***"); g.add_argument("--description")
    a = p.parse_args(argv)
    try:
        if a.cmd == "parse":
            r = parse(a.payload)
            print(f"key={r.key or r.dynamic_url} name={r.name} city={r.city} "
                  f"amount={r.amount} txid={r.txid}")
        else:
            print(generate(a.key, a.name, a.city, a.amount, a.txid, a.description))
    except PixError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
