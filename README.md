# PixBR — strict Pix BR Code parser/validator/generator

**Discipline: Precision** (Code Olympics Winter Championship 2026)

Parser, validador e gerador de **Pix BR Code** (padrão EMVCo adotado pelo
Banco Central do Brasil) em Python puro, sem dependências externas —
a strict parser for Brazil's Pix "copia e cola" payloads, built for
hostile-input correctness.

Brazil's Pix payloads are EMV TLV strings that move real money, yet
generators in the wild ship length errors: our test suite includes a
published payment-provider docs example whose description length is
wrong — a strict parser must reject it even though its CRC matches.
PixBR parses, validates and generates these payloads with that
correctness as the whole point: **reject rather than repair**, because
a payment payload that needs guessing is a payment to the wrong place.

## Run

Python 3.10+, standard library only. No network, no payment is made.

```sh
python3 -m unittest discover -s tests -v   # 16 tests, one command
python3 pixbr.py generate --key loja@exemplo.com.br --name "José Açougue" \
    --city "São Paulo" --amount 123.45 --txid Pedido42
python3 pixbr.py parse <payload>
```

See [DEMO.md](DEMO.md) for a full transcript: generate → parse →
hostile input rejected → tests.

## API

```python
from pixbr import PixError, crc16, generate, parse

codigo = generate(
    key="pix@exemplo.com.br",   # fictional example key
    name="João da Silva",
    city="São Paulo",
    amount="25.50",             # optional; str or Decimal, never float money
    txid="PEDIDO123",
    description="Mensalidade",  # optional
)
print(codigo)
# 00020126550014br.gov.bcb.pix0118pix@exemplo.com.br0211Mensalidade520400005303986540525.505802BR5913JOAO DA SILVA6009SAO PAULO62130509PEDIDO12363045F6D

dados = parse(codigo)           # strict validation included
print(dados.key)                # pix@exemplo.com.br
print(dados.name)               # JOAO DA SILVA (normalized: no accents, uppercase)
print(dados.city)               # SAO PAULO
print(dados.amount)             # Decimal('25.50')
print(dados.txid)               # PEDIDO123

# Validation = parse and catch PixError (message names the failing field):
try:
    parse(codigo.replace("25.50", "99.99"))
except PixError as e:
    print(e)                    # field 63: CRC mismatch (got 5F6D, want 04A4)

crc16(b"123456789")             # CRC16-CCITT (poly 0x1021, init 0xFFFF) -> int
```

Without `amount`, the payload is generated with no fixed value (the
payer types the amount): `generate("pix@exemplo.com.br", "João da Silva", "São Paulo")`.

## What is checked

- CRC16-CCITT (field 63) must be last, 4 hex digits, and match.
- Strict TLV: numeric tags/lengths, no truncation, no overrun, no
  duplicate tags — at top level and inside fields 26/62.
- Required fields, format indicator `01`, currency `986` (BRL),
  country `BR`, 4-digit MCC, name ≤25 / city ≤15 chars.
- Merchant account: GUI `br.gov.bcb.pix`, exactly one of static key
  or dynamic URL (scheme-less, ≤77 chars) — both or neither is rejected.
- Amount via `Decimal` (never float), positive, ≤2 decimals;
  `NaN`/`Infinity` amounts are rejected, not formatted into a payload.
  Txid is 1–25 alphanumeric chars or `***`.
- Generation normalizes name/city (accents stripped, uppercase,
  length-capped) and refuses invalid keys/amounts/txids instead of
  emitting a payload a bank would reject.
- Every failure raises `PixError` naming the field — no silent
  acceptance, and the CLI exits 1 with `error: field …` instead of a
  stack trace.

## How the BR Code works (resumo)

Um BR Code é uma sequência de campos **TLV** (Type-Length-Value): ID de
2 dígitos, tamanho de 2 dígitos e o valor. Os campos usados aqui:

| ID | Campo | Exemplo |
| --- | --- | --- |
| `00` | Payload Format Indicator | `01` |
| `26` | Merchant Account Information (subcampo `00` = GUI `br.gov.bcb.pix`, `01` = chave, `02` = descrição, `25` = URL dinâmica) | — |
| `52` | Merchant Category Code | `0000` |
| `53` | Moeda (ISO 4217 numérico) | `986` (BRL) |
| `54` | Valor (opcional) | `25.50` |
| `58` | País | `BR` |
| `59` | Nome do recebedor (máx. 25) | `JOAO DA SILVA` |
| `60` | Cidade do recebedor (máx. 15) | `SAO PAULO` |
| `62` | Additional Data (subcampo `05` = `txid`) | `PEDIDO123` |
| `63` | CRC16-CCITT sobre todo o payload + `6304` | 4 hex maiúsculos |

## Repository structure

| Arquivo | Descrição |
| --- | --- |
| `pixbr.py` | Módulo principal: parser, validador, gerador e CLI |
| `tests/test_pixbr.py` | 16 testes automatizados com `unittest` |
| `DEMO.md` | Transcript de demonstração (generate → parse → hostile → testes) |
| `README.md` | Este documento |

## Decisions

- Reject rather than repair: a payment payload that needs guessing
  is a payment to the wrong place.
- `Decimal` for money; amounts are formatted with exactly 2 decimals,
  and non-finite amounts (`NaN`, `Infinity`) never reach formatting.
- Unknown top-level fields are preserved in `extra` (forward
  compatibility) but known fields are fully validated.
- Errors name the field (`field 26/00: GUI must be br.gov.bcb.pix`),
  so a rejection is debuggable without reading the parser.

## Limitations

- Gera apenas BR Code **estático** (chave Pix); payloads com URL
  dinâmica são lidos/validados, mas o conteúdo da URL (o JSON da
  cobrança) está fora do escopo. Não gera cobrança dinâmica nem
  consulta PSP/banco.
- Este projeto **não realiza pagamentos**: ele só gera, lê e valida a
  string do código. Confira sempre recebedor e valor no seu
  aplicativo bancário antes de pagar. Not bank-certified.
- Nome e cidade são normalizados (sem acentos, em maiúsculas) e
  truncados nos limites do padrão (25 e 15 caracteres).

## Code Olympics

Repositório público criado para o **Code Olympics Winter Championship
2026**, disciplina **Precision**: parser, validador e gerador de Pix
BR Code com 16 testes automatizados que os juízes podem rodar com um
comando (`python3 -m unittest discover -s tests -v`).

## AI use / Divulgação de uso de IA

Built with an AI coding agent (Muse) during the event window, as
allowed by rule R7; the entrant can explain every part. Tests were
written against the EMV/BR Code structure and include a real-world
malformed example found in payment-provider documentation.

Este projeto foi criado com auxílio de inteligência artificial
(Muse), a pedido do autor do repositório: o código de `pixbr.py`, os
16 testes de `tests/test_pixbr.py` e esta documentação foram escritos
com esse auxílio. Revise o código antes de qualquer uso em produção.
