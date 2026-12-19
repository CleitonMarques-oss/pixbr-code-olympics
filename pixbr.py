"""Parser, validador e gerador de Pix BR Code (padrão EMVCo / BCB).

Projeto criado para o Code Olympics. Sem dependências externas:
usa apenas a biblioteca padrão do Python 3.

Um BR Code é uma sequência de campos TLV (Type-Length-Value):
cada campo tem um ID de 2 dígitos, um tamanho de 2 dígitos e o valor.
O último campo (63) é o CRC16-CCITT calculado sobre todo o payload,
incluindo o literal "6304".

Divulgação de uso de IA: este código foi escrito com auxílio de
inteligência artificial (Muse), a pedido do autor do repositório.
Revise antes de usar em produção.
"""

from __future__ import annotations

import re
import unicodedata
from decimal import Decimal, InvalidOperation

GUI_PIX = "br.gov.bcb.pix"
MOEDA_BRL = "986"  # ISO 4217 numérico do real
PAIS_BR = "BR"
_TXID_RE = re.compile(r"^[A-Za-z0-9]{1,25}$")


def crc16_ccitt(payload: str) -> str:
    """Calcula o CRC16-CCITT (polinômio 0x1021, inicial 0xFFFF).

    Retorna 4 caracteres hexadecimais maiúsculos, como exige o BR Code.
    """
    crc = 0xFFFF
    for byte in payload.encode("utf-8"):
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return format(crc, "04X")


def _tlv(campo_id: str, valor: str) -> str:
    if len(valor) > 99:
        raise ValueError(f"Campo {campo_id} excede 99 caracteres")
    return f"{campo_id}{len(valor):02d}{valor}"


def _parse_tlv(payload: str) -> dict[str, str]:
    """Divide um payload TLV em um dicionário {id: valor}."""
    campos: dict[str, str] = {}
    pos = 0
    while pos < len(payload):
        if pos + 4 > len(payload):
            raise ValueError("Payload truncado: cabeçalho TLV incompleto")
        campo_id = payload[pos:pos + 2]
        tamanho_txt = payload[pos + 2:pos + 4]
        if not campo_id.isdigit() or not tamanho_txt.isdigit():
            raise ValueError(f"Cabeçalho TLV inválido na posição {pos}")
        tamanho = int(tamanho_txt)
        inicio = pos + 4
        fim = inicio + tamanho
        if fim > len(payload):
            raise ValueError(f"Campo {campo_id} declara {tamanho} caracteres, "
                             "mas o payload termina antes")
        campos[campo_id] = payload[inicio:fim]
        pos = fim
    return campos


def _normalizar(texto: str, limite: int) -> str:
    """Remove acentos, converte para maiúsculas e trunca no limite."""
    sem_acento = unicodedata.normalize("NFKD", texto)
    ascii_txt = sem_acento.encode("ascii", "ignore").decode("ascii")
    return ascii_txt.strip().upper()[:limite]


def generate_pixbr(chave: str, nome: str, cidade: str,
                   valor: str | float | Decimal | None = None,
                   txid: str = "***", descricao: str | None = None) -> str:
    """Gera um Pix BR Code estático (copia e cola).

    Args:
        chave: chave Pix do recebedor (e-mail, telefone, CPF/CNPJ ou aleatória).
        nome: nome do recebedor (máx. 25 caracteres após normalização).
        cidade: cidade do recebedor (máx. 15 caracteres após normalização).
        valor: valor da cobrança em reais; None gera código sem valor fixo.
        txid: identificador da transação (1-25 alfanuméricos) ou "***".
        descricao: descrição opcional exibida ao pagador.

    Returns:
        A string completa do BR Code, já com o CRC16 no final.
    """
    chave = chave.strip()
    if not chave:
        raise ValueError("A chave Pix não pode ser vazia")
    if txid != "***" and not _TXID_RE.match(txid):
        raise ValueError("txid deve ter 1-25 caracteres alfanuméricos ou ser '***'")

    conta = _tlv("00", GUI_PIX) + _tlv("01", chave)
    if descricao:
        conta += _tlv("02", descricao.strip()[:50])

    payload = _tlv("00", "01")            # Payload Format Indicator
    payload += _tlv("26", conta)          # Merchant Account Information (Pix)
    payload += _tlv("52", "0000")        # Merchant Category Code
    payload += _tlv("53", MOEDA_BRL)      # Moeda: real (986)
    if valor is not None:
        try:
            valor_dec = Decimal(str(valor)).quantize(Decimal("0.01"))
        except InvalidOperation as exc:
            raise ValueError(f"Valor inválido: {valor!r}") from exc
        if valor_dec <= 0:
            raise ValueError("O valor deve ser maior que zero")
        payload += _tlv("54", format(valor_dec, ".2f"))
    payload += _tlv("58", PAIS_BR)        # País
    payload += _tlv("59", _normalizar(nome, 25))
    payload += _tlv("60", _normalizar(cidade, 15))
    payload += _tlv("62", _tlv("05", txid))  # Additional Data / txid
    payload += "6304"                     # CRC16 entra no próprio cálculo
    return payload + crc16_ccitt(payload)


def parse_pixbr(payload: str) -> dict:
    """Faz o parse de um BR Code e devolve os campos nomeados.

    Levanta ValueError se o payload estiver malformado. Não confere o
    CRC: para isso, use validate_pixbr().
    """
    if not isinstance(payload, str) or not payload.strip():
        raise ValueError("Payload vazio")
    payload = payload.strip()
    campos = _parse_tlv(payload)
    conta = _parse_tlv(campos.get("26", "")) if "26" in campos else {}
    adicional = _parse_tlv(campos.get("62", "")) if "62" in campos else {}
    valor_txt = campos.get("54")
    return {
        "payload_format": campos.get("00"),
        "gui": conta.get("00"),
        "chave": conta.get("01"),
        "descricao": conta.get("02"),
        "mcc": campos.get("52"),
        "moeda": campos.get("53"),
        "valor": Decimal(valor_txt) if valor_txt else None,
        "pais": campos.get("58"),
        "nome": campos.get("59"),
        "cidade": campos.get("60"),
        "txid": adicional.get("05"),
        "crc": campos.get("63"),
        "campos": campos,
    }


def validate_pixbr(payload: str) -> bool:
    """Retorna True se o BR Code for um Pix válido.

    Confere: estrutura TLV, campos obrigatórios, GUI do Pix,
    moeda 986 (BRL), país BR e o CRC16 final.
    """
    try:
        dados = parse_pixbr(payload)
    except (ValueError, InvalidOperation):
        return False
    if dados["payload_format"] != "01":
        return False
    if dados["gui"] != GUI_PIX or not dados["chave"]:
        return False
    if dados["moeda"] != MOEDA_BRL or dados["pais"] != PAIS_BR:
        return False
    if not dados["nome"] or not dados["cidade"] or not dados["crc"]:
        return False
    corpo = payload.strip()[:-4]  # tudo, exceto os 4 dígitos do CRC
    return crc16_ccitt(corpo) == dados["crc"].upper()


__all__ = ["crc16_ccitt", "generate_pixbr", "parse_pixbr", "validate_pixbr"]
