# pixbr-code-olympics

Parser, validador e gerador de **Pix BR Code** (padrão EMVCo adotado pelo Banco Central do Brasil) em Python puro, sem dependências externas. Projeto criado para o **Code Olympics**.

## Funcionalidades

- **Gerador** (`generate_pixbr`): monta um BR Code estático (copia e cola) a partir de chave Pix, nome, cidade, valor opcional, `txid` e descrição opcional, já com o CRC16 final.
- **Parser** (`parse_pixbr`): quebra um BR Code nos seus campos nomeados (chave, nome, cidade, valor, moeda, país, `txid`, CRC etc.).
- **Validador** (`validate_pixbr`): confere a estrutura TLV, os campos obrigatórios, a GUI `br.gov.bcb.pix`, a moeda `986` (BRL), o país `BR` e o CRC16-CCITT.
- **CRC16** (`crc16_ccitt`): implementação do CRC16-CCITT (polinômio `0x1021`, valor inicial `0xFFFF`) exigido pelo BR Code.

## Estrutura do repositório

| Arquivo | Descrição |
| --- | --- |
| `pixbr.py` | Módulo principal: parser, validador e gerador |
| `test_pixbr.py` | 12 testes automatizados com `unittest` |
| `README.md` | Este documento |

## Como usar

Requer apenas Python 3.10 ou superior (biblioteca padrão).

### Gerar um BR Code

```python
from pixbr import generate_pixbr

codigo = generate_pixbr(
    chave="pix@exemplo.com.br",   # chave fictícia de exemplo
    nome="João da Silva",
    cidade="São Paulo",
    valor="25.50",
    txid="PEDIDO123",
    descricao="Mensalidade",      # opcional
)
print(codigo)
# 000201...6304XXXX  (XXXX = CRC16)
```

Sem `valor`, o código é gerado sem valor fixo (quem paga informa o valor):

```python
codigo_sem_valor = generate_pixbr("pix@exemplo.com.br", "João da Silva", "São Paulo")
```

### Fazer parse de um BR Code

```python
from pixbr import parse_pixbr

dados = parse_pixbr(codigo)
print(dados["chave"])    # pix@exemplo.com.br
print(dados["nome"])     # JOAO DA SILVA (normalizado: sem acento, maiúsculas)
print(dados["cidade"])   # SAO PAULO
print(dados["valor"])    # Decimal('25.50')
print(dados["txid"])     # PEDIDO123
```

### Validar um BR Code

```python
from pixbr import validate_pixbr

print(validate_pixbr(codigo))  # True
print(validate_pixbr(codigo.replace("25.50", "99.99")))  # False: CRC não confere
```

## Como rodar os testes

São **12 testes** cobrindo geração, parse, validação, CRC, valor opcional, `txid`, descrição, payload adulterado, payload malformado e entradas inválidas:

```bash
python -m unittest -v
```

Saída esperada: `Ran 12 tests` e `OK`.

## Como o BR Code funciona (resumo)

Um BR Code é uma sequência de campos **TLV** (Type-Length-Value): ID de 2 dígitos, tamanho de 2 dígitos e o valor. Os campos usados aqui:

| ID | Campo | Exemplo |
| --- | --- | --- |
| `00` | Payload Format Indicator | `01` |
| `26` | Merchant Account Information (subcampo `00` = GUI `br.gov.bcb.pix`, `01` = chave, `02` = descrição) | — |
| `52` | Merchant Category Code | `0000` |
| `53` | Moeda (ISO 4217 numérico) | `986` (BRL) |
| `54` | Valor (opcional) | `25.50` |
| `58` | País | `BR` |
| `59` | Nome do recebedor (máx. 25) | `JOAO DA SILVA` |
| `60` | Cidade do recebedor (máx. 15) | `SAO PAULO` |
| `62` | Additional Data (subcampo `05` = `txid`) | `PEDIDO123` |
| `63` | CRC16-CCITT sobre todo o payload + `6304` | 4 hex maiúsculos |

## Limitações

- Gera apenas BR Code **estático** (chave Pix); não gera cobrança dinâmica nem consulta PSP/banco.
- Este projeto **não realiza pagamentos**: ele só gera, lê e valida a string do código. Confira sempre recebedor e valor no seu aplicativo bancário antes de pagar.
- Nome e cidade são normalizados (sem acentos, em maiúsculas) e truncados nos limites do padrão (25 e 15 caracteres).

## Code Olympics

Repositório público criado para o **Code Olympics**, reunindo parser, validador e gerador de Pix BR Code com 12 testes automatizados.

## Divulgação de uso de IA

Este projeto foi criado com auxílio de inteligência artificial (Muse), a pedido do autor do repositório: o código de `pixbr.py`, os 12 testes de `test_pixbr.py` e esta documentação foram escritos com esse auxílio. Revise o código antes de qualquer uso em produção.
