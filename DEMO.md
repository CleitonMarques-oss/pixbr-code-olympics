# PixBR — demo transcript (Precision)

Stdlib-only Python 3.10+. No network, no payment is made; example key is fictional.

## 1. Generate a static Pix BR Code
```sh
$ python3 pixbr.py generate --key loja@exemplo.com.br --name "José Açougue" \
    --city "São Paulo" --amount 123.45 --txid Pedido42
00020126410014br.gov.bcb.pix0119loja@exemplo.com.br5204000053039865406123.455802BR5912JOSE ACOUGUE6009SAO PAULO62120508Pedido426304653B
```
Name/city are normalized (accents stripped, uppercase, length-capped);
amount goes through `Decimal`, never float.

## 2. Parse it back (strict validation included)
```sh
$ python3 pixbr.py parse "00020126410014br.gov.bcb.pix0119loja@exemplo.com.br5204000053039865406123.455802BR5912JOSE ACOUGUE6009SAO PAULO62120508Pedido426304653B"
key=loja@exemplo.com.br name=JOSE ACOUGUE city=SAO PAULO amount=123.45 txid=Pedido42
```

## 3. Hostile input is rejected, not repaired
Tampering the amount (123.45 -> 999.99) without fixing the CRC:
```sh
$ python3 pixbr.py parse <tampered-payload>
error: field 63: CRC mismatch (got 653B, want B9C4)   # exit code 1
```
The suite also rejects: truncated/overrun TLV, duplicate tags (top level and
inside 26/62), wrong GUI/currency/country, NaN/Infinity/negative amounts,
invalid txid, and a published docs example whose description length is wrong
even though its CRC matches.

## 4. Tests (one command)
```sh
$ python3 -m unittest discover -s tests -v
Ran 16 tests in 0.025s
OK
```

## AI use
Built with an AI coding agent (Muse) during the event window, as allowed by
rule R7; the entrant can explain every part.
