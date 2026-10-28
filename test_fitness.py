"""
Unit test fungsi fitness (peran: Programmer Fitness & Validasi).
Jalankan:  python -m unittest test_fitness -v
Semua jadwal uji dibuat tangan sehingga hasil yang benar bisa dihitung manual.
"""
import unittest

from ga_penjadwalan import Data, fitness, hitung_pelanggaran, rincian_pelanggaran

N_RUANG = 2


def buat_data():
    # 3 sesi, 2 ruang (kapasitas 30 dan 60)
    return Data(
        nama=["MK1", "MK2", "MK3"],
        dosen=["Dosen A", "Dosen A", "Dosen B"],      # sesi 0 dan 1 satu dosen
        kelompok=[{"X"}, {"Y"}, {"X", "Y"}],           # sesi 2 milik dua kelompok
        mhs=[25, 25, 50],
        ruang=["R-kecil", "R-besar"],
        kapasitas=[30, 60],
    )


def gen(slot, ruang):
    """Kodekan posisi (slot, ruang) menjadi satu gen."""
    return slot * N_RUANG + ruang


class TestFitness(unittest.TestCase):
    def setUp(self):
        self.d = buat_data()

    def test_jadwal_valid(self):
        # semua sesi di slot berbeda, sesi 2 (50 mhs) di ruang besar
        ind = [gen(0, 0), gen(1, 0), gen(2, 1)]
        self.assertEqual(hitung_pelanggaran(ind, self.d), 0)
        self.assertEqual(fitness(ind, self.d), 1.0)

    def test_dosen_bentrok(self):
        # sesi 0 dan 1 (Dosen A) di slot sama, ruang berbeda
        ind = [gen(0, 0), gen(0, 1), gen(2, 1)]
        self.assertEqual(rincian_pelanggaran(ind, self.d), (1, 0, 0, 0))

    def test_ruang_bentrok(self):
        # sesi 0 dan 2 di slot dan ruang sama (juga satu kelompok X, kapasitas aman di R-besar)
        ind = [gen(0, 1), gen(1, 0), gen(0, 1)]
        # ruang 1, kelompok X 1 (sesi 0 dan 2 sama-sama X), dosen 0, kapasitas 0
        self.assertEqual(rincian_pelanggaran(ind, self.d), (0, 1, 1, 0))

    def test_kelompok_bentrok_himpunan(self):
        # sesi 1 (Y) dan sesi 2 ({X,Y}) di slot sama: irisan {Y} tidak kosong
        ind = [gen(0, 0), gen(1, 0), gen(1, 1)]
        self.assertEqual(rincian_pelanggaran(ind, self.d), (0, 0, 1, 0))

    def test_kapasitas_kurang(self):
        # sesi 2 (50 mhs) ditaruh di ruang kecil (kapasitas 30)
        ind = [gen(0, 1), gen(1, 1), gen(2, 0)]
        self.assertEqual(rincian_pelanggaran(ind, self.d), (0, 0, 0, 1))

    def test_fitness_turun_saat_pelanggaran_naik(self):
        valid = [gen(0, 0), gen(1, 0), gen(2, 1)]
        satu = [gen(0, 0), gen(0, 1), gen(2, 1)]       # 1 pelanggaran
        self.assertAlmostEqual(fitness(satu, self.d), 1 / 2)
        self.assertGreater(fitness(valid, self.d), fitness(satu, self.d))


if __name__ == "__main__":
    unittest.main()
