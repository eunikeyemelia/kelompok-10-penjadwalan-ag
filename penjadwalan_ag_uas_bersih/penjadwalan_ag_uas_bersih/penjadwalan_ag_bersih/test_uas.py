"""
Unit test fitness berbobot dan repair operator tahap UAS.
Jalankan:  python -m unittest test_uas -v
Semua jadwal uji dibuat tangan sehingga hasil yang benar bisa dihitung manual.
"""
import os
import random
import tempfile
import unittest

import ga_penjadwalan as ga
from ga_penjadwalan import Data
from ga_uas import Penilai, muat_preferensi

N_RUANG = 2
SENIN, SELASA = 0, 1


def pos(hari, sh, ruang):
    """Kodekan (hari, slot dalam hari, ruang) menjadi satu gen."""
    return (hari * ga.N_SLOT_PER_HARI + sh) * N_RUANG + ruang


def buat_data():
    # 4 sesi, 2 ruang (kapasitas 30 dan 60)
    return Data(
        nama=["MK1", "MK2", "MK3", "MK4"],
        dosen=["Dosen A", "Dosen A", "Dosen B", "Dosen C"],
        kelompok=[{"X"}, {"Y"}, {"X", "Y"}, {"X"}],
        mhs=[25, 25, 50, 25],
        ruang=["R-kecil", "R-besar"],
        kapasitas=[30, 60],
    )


class TestPenilai(unittest.TestCase):
    def setUp(self):
        self.d = buat_data()
        # Dosen A menghindari hari Senin dan slot ke-5 (indeks 4)
        self.p = Penilai(self.d, {"Dosen A": ({SENIN}, {4})})
        # jadwal dasar tanpa pelanggaran apa pun: Selasa, sesi berurutan
        self.dasar = [pos(SELASA, 0, 0), pos(SELASA, 2, 1), pos(SELASA, 1, 1), pos(SELASA, 2, 0)]

    def test_jadwal_tanpa_pelanggaran(self):
        self.assertEqual(self.p.nilai(self.dasar), (0, 0, 0, 0))
        self.assertEqual(self.p.penalti(self.dasar), 0)
        self.assertEqual(Penilai.fitness_dari_penalti(0), 1.0)

    def test_bentrok_dosen_dihitung_keras(self):
        ind = list(self.dasar)
        ind[1] = pos(SELASA, 0, 1)  # MK2 (Dosen A) satu slot dengan MK1 (Dosen A)
        k, *_ = self.p.nilai(ind)
        self.assertEqual(k, 1)
        self.assertGreaterEqual(self.p.penalti(ind), 100)

    def test_s1_preferensi_dosen(self):
        ind = list(self.dasar)
        ind[0] = pos(SENIN, 0, 0)  # MK1 (Dosen A) pada hari Senin
        k, s1, s2, s3 = self.p.nilai(ind)
        self.assertEqual((k, s1, s3), (0, 1, 0))

    def test_s1_menghindari_slot_tertentu(self):
        ind = list(self.dasar)
        ind[1] = pos(SELASA, 4, 1)  # MK2 (Dosen A) pada slot ke-5
        _, s1, _, s3 = self.p.nilai(ind)
        self.assertEqual(s1, 1)
        self.assertEqual(s3, 1)  # slot ke-5 juga dihitung sebagai sesi sore

    def test_s3_sesi_sore(self):
        ind = list(self.dasar)
        ind[3] = pos(SELASA, 4, 0)  # MK4 (Dosen C, tanpa preferensi) di slot ke-5
        _, s1, _, s3 = self.p.nilai(ind)
        self.assertEqual((s1, s3), (0, 1))

    def test_s2_jeda_panjang(self):
        # kelompok X: MK1 di slot 1 dan MK4 di slot 4 (dua slot kosong), MK3 di hari lain
        ind = [pos(SELASA, 0, 0), pos(SELASA, 1, 0), pos(2, 0, 1), pos(SELASA, 3, 0)]
        k, s1, s2, s3 = self.p.nilai(ind)
        self.assertEqual(k, 0)
        self.assertEqual(s2, 2)

    def test_jeda_satu_slot_dihitung_satu(self):
        ind = [pos(SELASA, 0, 0), pos(SELASA, 1, 0), pos(2, 0, 1), pos(SELASA, 2, 0)]
        # kelompok X (MK1 slot 0, MK4 slot 2): satu slot kosong; MK3 hari lain
        _, _, s2, _ = self.p.nilai(ind)
        self.assertEqual(s2, 1)

    def test_satu_pelanggaran_keras_lebih_mahal_dari_semua_lunak(self):
        lunak_semua = [pos(SENIN, 0, 0), pos(SENIN, 4, 0), pos(SELASA, 4, 1), pos(SELASA, 1, 1)]
        keras_satu = list(self.dasar)
        keras_satu[1] = pos(SELASA, 0, 1)  # satu bentrok dosen
        self.assertEqual(self.p.nilai(keras_satu)[0], 1)
        self.assertEqual(self.p.nilai(lunak_semua)[0], 0)
        self.assertGreater(self.p.penalti(keras_satu), self.p.penalti(lunak_semua))

    def test_kapasitas_kurang(self):
        ind = list(self.dasar)
        ind[2] = pos(SELASA, 1, 0)  # MK3 (50 mhs) di ruang kecil (30)
        self.assertEqual(self.p.nilai(ind)[0], 1)


class TestRepair(unittest.TestCase):
    def test_repair_menghilangkan_bentrok(self):
        d = buat_data()
        p = Penilai(d, {})
        random.seed(7)
        # semua sesi ditumpuk pada slot dan ruang yang sama: banyak bentrok keras
        ind = [pos(SELASA, 0, 1)] * 4
        self.assertGreater(p.nilai(ind)[0], 0)
        p.perbaiki(ind, maks_coba=300)
        self.assertEqual(p.nilai(ind)[0], 0)

    def test_repair_tidak_mengubah_jadwal_valid(self):
        d = buat_data()
        p = Penilai(d, {})
        ind = [pos(SELASA, 0, 0), pos(SELASA, 2, 1), pos(SELASA, 1, 1), pos(SELASA, 2, 0)]
        asli = list(ind)
        p.perbaiki(ind)
        self.assertEqual(ind, asli)


class TestPreferensi(unittest.TestCase):
    def test_muat_preferensi(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("dosen,hari_dihindari,slot_dihindari\nBu A,Jumat;Senin,1;5\nBu B,,\n")
            path = f.name
        try:
            pref = muat_preferensi(path)
        finally:
            os.unlink(path)
        self.assertEqual(pref["Bu A"], ({4, 0}, {0, 4}))
        self.assertEqual(pref["Bu B"], (set(), set()))


if __name__ == "__main__":
    unittest.main()
