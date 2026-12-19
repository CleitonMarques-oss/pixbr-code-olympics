import sys, unittest
from decimal import Decimal
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
from pixbr import PixError, crc16, generate, parse

# Static payload fixture (CRC16-CCITT verified by test_bcb_example).
BCB = ("00020126580014BR.GOV.BCB.PIX0136"
       "123e4567-e89b-12d3-a456-426655440000"
       "5204000053039865802BR5913Fulano de Tal6008BRASILIA"
       "62070503***6304976B")
# Mercado Pago docs example: description length 17 for a 15-char value.
# A strict parser must reject it even though its CRC matches.
MP_DOCS = ("00020126600014br.gov.bcb.pix0117john@yourdomain.com0217additional data"
           "520400005303986540510.005802BR5913Maria Silva6008Brasilia"
           "62070503***6304E2CA")

class TestParse(unittest.TestCase):
    def test_bcb_example(self):
        r = parse(BCB)
        self.assertEqual(r.name, "Fulano de Tal"); self.assertEqual(r.city, "BRASILIA")
        self.assertIsNone(r.amount); self.assertEqual(r.txid, "***")
    def test_docs_example_with_bad_length_rejected(self):
        with self.assertRaises(PixError): parse(MP_DOCS)
    def test_roundtrip(self):
        s = generate("loja@exemplo.com.br", "José Açougue Central LTDA", "São Paulo",
                     amount="123.45", txid="Pedido42")
        r = parse(s)
        self.assertEqual(r.amount, Decimal("123.45")); self.assertEqual(r.txid, "Pedido42")
        self.assertEqual(r.name, "JOSE ACOUGUE CENTRAL LTDA")  # 25-char cap
        self.assertEqual(r.city, "SAO PAULO")
    def test_crc_tamper(self):
        s = generate("a@b.com", "Loja", "Recife", amount="1.00")
        bad = s.replace("1.00", "9.00")
        with self.assertRaisesRegex(PixError, "CRC mismatch"): parse(bad)
    def test_hostile_inputs(self):
        for bad in ["", " ", BCB + " ", " " + BCB, BCB[:-1], BCB + "00",
                    "000201", "ZZZZ", BCB.replace("6304", "6305"),
                    BCB.replace("BRASILIA", "BRASILIA\x00")]:
            with self.assertRaises(PixError, msg=repr(bad)): parse(bad)
    def test_duplicate_tag(self):
        body = BCB[:-8] + "5802BR" + "6304"
        dup = body + f"{crc16(body.encode()):04X}"
        with self.assertRaisesRegex(PixError, "duplicate"): parse(dup)
        # Duplicate subfield inside 26 (two Pix keys) is also rejected.
        mai = "0014br.gov.bcb.pix" + "0107a@b.com" + "0107c@d.com"
        body = ("000201" + f"26{len(mai):02d}{mai}" + "520400005303986"
                "5802BR5904LOJA6006RECIFE62070503***6304")
        with self.assertRaisesRegex(PixError, "duplicate"):
            parse(body + f"{crc16(body.encode()):04X}")
    def test_wrong_currency_and_country(self):
        for old, new in [("5303986", "5303840"), ("5802BR", "5802US")]:
            body = BCB[:-8].replace(old, new) + "6304"
            s = body + f"{crc16(body.encode()):04X}"
            with self.assertRaises(PixError): parse(s)
    def test_amount_rules(self):
        for amt in ["0", "-1", "1.234", "1,00", "abc"]:
            with self.assertRaises(PixError, msg=amt):
                generate("a@b.com", "Loja", "Recife", amount=amt)
    def test_txid_rules(self):
        for tx in ["com espaço", "a" * 26, "tx-1", ""]:
            with self.assertRaises(PixError, msg=tx):
                generate("a@b.com", "Loja", "Recife", txid=tx)
    def test_key_rules(self):
        for k in ["", "a b@c.com", "x" * 78]:
            with self.assertRaises(PixError, msg=k): generate(k, "Loja", "Recife")
    def test_dynamic_url_payload(self):
        mai = "0014br.gov.bcb.pix" + "2528pix.exemplo.com/qr/v2/abc123"
        body = ("000201" + f"26{len(mai):02d}{mai}" + "520400005303986"
                "5802BR5904LOJA6006RECIFE62070503***6304")
        r = parse(body + f"{crc16(body.encode()):04X}")
        self.assertEqual(r.dynamic_url, "pix.exemplo.com/qr/v2/abc123")
    def test_no_float_money(self):
        s = generate("a@b.com", "Loja", "Recife", amount=Decimal("0.10"))
        self.assertIn("54040.10", s)

class TestHostileExtra(unittest.TestCase):
    def _with_crc(self, body):
        return body + f"{crc16(body.encode()):04X}"
    def test_huge_and_nonstring(self):
        for bad in ["0" * 100000, None, 123, b"000201"]:
            with self.assertRaises(PixError): parse(bad)
    def test_both_key_and_url_rejected(self):
        mai = "0014br.gov.bcb.pix" + "0107a@b.com" + "2510pix.ex.com"
        body = ("000201" + f"26{len(mai):02d}{mai}" + "520400005303986"
                "5802BR5904LOJA6006RECIFE62070503***6304")
        with self.assertRaisesRegex(PixError, "exactly one"): parse(self._with_crc(body))
    def test_wrong_gui_and_zero_amount(self):
        with self.assertRaises(PixError):
            parse(self._with_crc(BCB[:-8].replace("BR.GOV.BCB.PIX", "BR.GOV.BCB.XXX") + "6304"))
        body = BCB[:-8].replace("5802BR", "54040.005802BR") + "6304"
        with self.assertRaisesRegex(PixError, "positive"): parse(self._with_crc(body))
    def test_description_roundtrip_and_cli_errors(self):
        s = generate("a@b.com", "Loja", "Recife", description="Pedido 42")
        self.assertEqual(parse(s).description, "Pedido 42")
        with self.assertRaises(PixError): generate("a@b.com", "!!!", "Recife")
        for amt in ["NaN", "Infinity", "-Infinity"]:
            with self.assertRaises(PixError, msg=amt):
                generate("a@b.com", "Loja", "Recife", amount=amt)

if __name__ == "__main__":
    unittest.main()
