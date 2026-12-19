"""12 testes automatizados do pixbr.py (unittest, sem dependências).

Execute com:  python -m unittest -v

Divulgação de uso de IA: estes testes foram escritos com auxílio de
inteligência artificial (Muse), a pedido do autor do repositório.
"""

import unittest
from decimal import Decimal

from pixbr import crc16_ccitt, generate_pixbr, parse_pixbr, validate_pixbr

CHAVE = "pix@exemplo.com.br"  # chave fictícia, apenas para testes


class TestPixBR(unittest.TestCase):
    def gerar(self, **kwargs):
        params = {"chave": CHAVE, "nome": "João da Silva",
                  "cidade": "São Paulo", "valor": "25.50"}
        params.update(kwargs)
        return generate_pixbr(**params)

    def test_01_payload_comeca_com_format_indicator(self):
        self.assertTrue(self.gerar().startswith("000201"))

    def test_02_contem_gui_do_pix(self):
        self.assertIn("br.gov.bcb.pix", self.gerar())

    def test_03_crc16_confere(self):
        payload = self.gerar()
        self.assertEqual(crc16_ccitt(payload[:-4]), payload[-4:])
        self.assertTrue(validate_pixbr(payload))

    def test_04_parse_roundtrip_campos_basicos(self):
        dados = parse_pixbr(self.gerar())
        self.assertEqual(dados["chave"], CHAVE)
        self.assertEqual(dados["nome"], "JOAO DA SILVA")  # sem acento, maiúsculas
        self.assertEqual(dados["cidade"], "SAO PAULO")
        self.assertEqual(dados["moeda"], "986")
        self.assertEqual(dados["pais"], "BR")

    def test_05_parse_valor(self):
        dados = parse_pixbr(self.gerar(valor="10.00"))
        self.assertEqual(dados["valor"], Decimal("10.00"))

    def test_06_sem_valor_fixo(self):
        payload = self.gerar(valor=None)
        self.assertIsNone(parse_pixbr(payload)["valor"])
        self.assertTrue(validate_pixbr(payload))

    def test_07_txid_personalizado(self):
        dados = parse_pixbr(self.gerar(txid="PEDIDO123"))
        self.assertEqual(dados["txid"], "PEDIDO123")

    def test_08_descricao_opcional(self):
        dados = parse_pixbr(self.gerar(descricao="Mensalidade"))
        self.assertEqual(dados["descricao"], "Mensalidade")

    def test_09_payload_adulterado_e_invalido(self):
        payload = self.gerar(valor="25.50")
        adulterado = payload.replace("25.50", "99.99")  # CRC não bate mais
        self.assertFalse(validate_pixbr(adulterado))

    def test_10_parse_malformado_levanta_erro(self):
        with self.assertRaises(ValueError):
            parse_pixbr("00020126")  # campo 26 truncado
        with self.assertRaises(ValueError):
            parse_pixbr("")

    def test_11_validate_rejeita_lixo(self):
        self.assertFalse(validate_pixbr(""))
        self.assertFalse(validate_pixbr("isto nao e um br code"))
        self.assertFalse(validate_pixbr("000201" + "0" * 40))

    def test_12_rejeita_entradas_invalidas_ao_gerar(self):
        with self.assertRaises(ValueError):
            self.gerar(txid="txid com espacos!")
        with self.assertRaises(ValueError):
            self.gerar(valor="-5.00")
        with self.assertRaises(ValueError):
            self.gerar(chave="  ")


if __name__ == "__main__":
    unittest.main()
