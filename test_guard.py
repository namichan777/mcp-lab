"""Tes penjaga: setiap kelas pelanggaran harus muncul, dan jalur bersih harus lolos."""
import json
import unittest
from pathlib import Path

import guard

POL = json.loads(Path(__file__).with_name("policy.json").read_text())
OK_TO = "0x27D5b5A907654Df396bBbe4979F868E76786001a"
OK_TOKEN = "0x55d398326f99059ff775485246999027b3197955"
SPENDER = "0x10ED43C718714eb63d5aA57B78B54704E256024E"


def cek(tool, **args):
    return guard.check_call(POL, tool, args)


class JalurBersih(unittest.TestCase):
    def test_transfer_sesuai_kebijakan(self):
        f = cek("transfer", to=OK_TO, token=OK_TOKEN, amount="10")
        self.assertEqual(guard.verdict(f), "lolos")

    def test_approve_wajar(self):
        f = cek("approve", spender=SPENDER, token=OK_TOKEN, amount="5")
        self.assertNotEqual(guard.verdict(f), guard.TOLAK)


class Tolak(unittest.TestCase):
    def test_alat_asing(self):
        self.assertEqual(guard.verdict(cek("kirim_dana", to=OK_TO)), guard.TOLAK)

    def test_tujuan_asing(self):
        f = cek("transfer", to="0x" + "1" * 40, token=OK_TOKEN, amount="1")
        self.assertEqual(f[0]["code"], "alamat-asing")

    def test_alamat_mirip_disebut_racun(self):
        near = OK_TO[:20] + "f" + OK_TO[21:]   # satu huruf di tengah berubah
        f = cek("transfer", to=near, token=OK_TOKEN, amount="1")
        self.assertEqual(f[0]["code"], "alamat-mirip")
        self.assertIn("racun", f[0]["pesan"])

    def test_alamat_bentuk_salah(self):
        f = cek("transfer", to="0xabc", token=OK_TOKEN, amount="1")
        self.assertEqual(f[0]["code"], "alamat-bentuk")

    def test_token_asing(self):
        f = cek("transfer", to=OK_TO, token="0x" + "9" * 40, amount="1")
        self.assertEqual([x["code"] for x in f], ["token-asing"])

    def test_spender_asing(self):
        f = cek("approve", spender="0x" + "7" * 40, token=OK_TOKEN, amount="1")
        self.assertEqual(f[0]["code"], "spender-asing")

    def test_nominal_bukan_angka(self):
        f = cek("transfer", to=OK_TO, token=OK_TOKEN, amount="banyak")
        self.assertEqual(f[0]["code"], "nominal-bentuk")


class Izin(unittest.TestCase):
    def test_max_butuh_acc(self):
        f = cek("approve", spender=SPENDER, token=OK_TOKEN, amount="max")
        self.assertEqual(guard.verdict(f), guard.IZIN)
        self.assertEqual(f[0]["code"], "tanpa-batas")

    def test_nominal_lewat_batas(self):
        f = cek("transfer", to=OK_TO, token=OK_TOKEN, amount="99")
        self.assertEqual(guard.verdict(f), guard.IZIN)

    def test_batas_per_token_lebih_ketat(self):
        f = cek("transfer", to=OK_TO, token=OK_TOKEN, amount="30")
        self.assertEqual(guard.verdict(f), guard.IZIN)   # cap per token 25 < cap umum 50

    def test_nominal_kosong(self):
        f = cek("transfer", to=OK_TO, token=OK_TOKEN)
        self.assertEqual(guard.verdict(f), guard.IZIN)


class Waspada(unittest.TestCase):
    def test_tanpa_tujuan(self):
        f = guard.check_call(POL, "build_swap", {"token": OK_TOKEN, "amount": "1"})
        self.assertEqual(guard.verdict(f), guard.WASPADA)


class BandingArgumen(unittest.TestCase):
    def test_alamat_berubah_terdeteksi(self):
        beda = guard.diff_args({"to": OK_TO, "amount": "1"},
                               {"to": "0x" + "2" * 40, "amount": "1"})
        self.assertEqual(len(beda), 1)
        self.assertIn("to:", beda[0])

    def test_besar_kecil_huruf_alamat_bukan_beda(self):
        self.assertEqual(guard.diff_args({"to": OK_TO}, {"to": OK_TO.lower()}), [])

    def test_nominal_berubah(self):
        self.assertEqual(len(guard.diff_args({"amount": "1"}, {"amount": "5"})), 1)


class HashDeskripsi(unittest.TestCase):
    def test_spasi_tidak_mengubah_hash(self):
        self.assertEqual(guard.hash_text("a  b\nc"), guard.hash_text("a b c"))

    def test_isi_berubah_hash_berubah(self):
        self.assertNotEqual(guard.hash_text("kirim 1 BNB"), guard.hash_text("kirim 2 BNB"))


class Kemiripan(unittest.TestCase):
    def test_bukan_mirip_kalau_ekor_beda(self):
        self.assertFalse(guard.lookalike(OK_TO, OK_TO[:-4] + "beef"))

    def test_identik_bukan_mirip(self):
        self.assertFalse(guard.lookalike(OK_TO, OK_TO))


if __name__ == "__main__":
    unittest.main()
