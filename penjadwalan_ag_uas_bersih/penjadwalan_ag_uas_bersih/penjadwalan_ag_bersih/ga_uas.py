"""
AG penjadwalan kuliah tahap UAS.

Pengembangan dari ga_penjadwalan.py (versi UTS, tidak diubah):
  1. Kendala lunak masuk ke fitness berbobot (S1 preferensi dosen, S2 jeda panjang
     mahasiswa, S3 sesi sore). Bobot kendala keras jauh lebih besar dari kendala lunak.
  2. Dua perbaikan operator: repair operator untuk gen bentrok dan mutasi adaptif.
  3. Pembanding: Simulated Annealing dan Hill Climbing dengan anggaran evaluasi sama.

Kromosom, operator seleksi, crossover, dan mutasi dasar dipakai ulang dari ga_penjadwalan.
"""
import csv
import math
import random
import statistics
import time

import ga_penjadwalan as ga

HARI = ga.HARI
N_SLOT = ga.N_SLOT
N_SLOT_PER_HARI = ga.N_SLOT_PER_HARI
SLOT_SORE = N_SLOT_PER_HARI - 1  # indeks slot ke-5 (17.00-19.30)

# Bobot fitness. Satu pelanggaran keras (100) harus selalu lebih mahal daripada
# gabungan pelanggaran lunak yang realistis, sehingga jadwal valid selalu diutamakan.
BOBOT_KERAS = 100
BOBOT_S1 = 3  # preferensi waktu dosen
BOBOT_S2 = 2  # jeda panjang antar sesi mahasiswa
BOBOT_S3 = 1  # sesi pada slot sore


# ---------------------------------------------------------------------------
# DATA PREFERENSI DOSEN
# ---------------------------------------------------------------------------
def muat_preferensi(path):
    """CSV: dosen, hari_dihindari, slot_dihindari. Beberapa nilai dipisah titik koma.
    Slot memakai nomor 1-5. Mengembalikan {dosen: (set indeks hari, set indeks slot)}."""
    pref = {}
    if not path:
        return pref
    nama_hari = {h.lower(): k for k, h in enumerate(HARI)}
    with open(path, newline="", encoding="utf-8") as f:
        for baris in csv.DictReader(f):
            hari = {nama_hari[x.strip().lower()]
                    for x in (baris.get("hari_dihindari") or "").split(";") if x.strip()}
            slot = {int(x) - 1
                    for x in (baris.get("slot_dihindari") or "").split(";") if x.strip()}
            pref[baris["dosen"].strip()] = (hari, slot)
    return pref


# ---------------------------------------------------------------------------
# PENILAI: kendala keras + kendala lunak
# ---------------------------------------------------------------------------
class Penilai:
    """Menghitung pelanggaran dan penalti terbobot untuk satu kromosom."""

    def __init__(self, data, pref=None, w_keras=BOBOT_KERAS,
                 w1=BOBOT_S1, w2=BOBOT_S2, w3=BOBOT_S3):
        self.d = data
        self.w_keras, self.w1, self.w2, self.w3 = w_keras, w1, w2, w3
        n_r = data.n_ruang
        n_pos = data.n_posisi
        self.n_pos = n_pos
        self.slot_of = [p // n_r for p in range(n_pos)]
        self.ruang_of = [p % n_r for p in range(n_pos)]
        self.hari_of = [(p // n_r) // N_SLOT_PER_HARI for p in range(n_pos)]
        self.sh_of = [(p // n_r) % N_SLOT_PER_HARI for p in range(n_pos)]
        self.klp = [tuple(sorted(k)) for k in data.kelompok]
        # pref_pen[i][slot] = 1 bila sesi i pada slot itu melanggar preferensi dosennya
        pref = pref or {}
        self.pref_pen = []
        for i in range(data.n_sesi):
            hari_x, slot_x = pref.get(data.dosen[i], (set(), set()))
            baris = []
            for s in range(N_SLOT):
                h, sh = divmod(s, N_SLOT_PER_HARI)
                baris.append(1 if (h in hari_x or sh in slot_x) else 0)
            self.pref_pen.append(baris)
        # biaya lunak lokal per (sesi, posisi), dipakai repair untuk memilih posisi
        self.biaya_lokal = [
            [w1 * self.pref_pen[i][self.slot_of[p]] + (w3 if self.sh_of[p] == SLOT_SORE else 0)
             for p in range(n_pos)]
            for i in range(data.n_sesi)
        ]

    # -- penilaian lengkap ---------------------------------------------------
    def nilai(self, ind):
        """Mengembalikan (keras, s1, s2, s3) sebagai jumlah pelanggaran mentah."""
        d = self.d
        slot_of, ruang_of = self.slot_of, self.ruang_of
        keras = 0
        per_slot = {}
        for i, pos in enumerate(ind):
            r = ruang_of[pos]
            if d.mhs[i] > d.kapasitas[r]:
                keras += 1
            per_slot.setdefault(slot_of[pos], []).append((i, r))
        for sesi in per_slot.values():
            n = len(sesi)
            if n < 2:
                continue
            for a in range(n):
                i, ri = sesi[a]
                for b in range(a + 1, n):
                    j, rj = sesi[b]
                    if ri == rj:
                        keras += 1
                    if d.dosen[i] == d.dosen[j]:
                        keras += 1
                    if d.kelompok[i] & d.kelompok[j]:
                        keras += 1
        s1 = s3 = 0
        pref_pen, sh_of, hari_of = self.pref_pen, self.sh_of, self.hari_of
        jadwal_klp = {}
        for i, pos in enumerate(ind):
            s1 += pref_pen[i][slot_of[pos]]
            sh = sh_of[pos]
            if sh == SLOT_SORE:
                s3 += 1
            h = hari_of[pos]
            for g in self.klp[i]:
                jadwal_klp.setdefault((g, h), []).append(sh)
        s2 = 0
        for lst in jadwal_klp.values():
            if len(lst) > 1:
                lst.sort()
                for a, b in zip(lst, lst[1:]):
                    jeda = b - a - 1  # jumlah slot kosong di antara dua sesi berurutan
                    if jeda > 0:  # satu slot kosong = jeda 2,5 jam, dihitung sebagai jeda panjang
                        s2 += jeda
        return keras, s1, s2, s3

    def penalti(self, ind):
        k, s1, s2, s3 = self.nilai(ind)
        return self.w_keras * k + self.w1 * s1 + self.w2 * s2 + self.w3 * s3

    def lunak_berbobot(self, rincian):
        _, s1, s2, s3 = rincian
        return self.w1 * s1 + self.w2 * s2 + self.w3 * s3

    @staticmethod
    def fitness_dari_penalti(p):
        return 1.0 / (1.0 + p)

    # -- repair operator -------------------------------------------------------
    def _layak(self, i, pos, per_slot, ind):
        d = self.d
        r = self.ruang_of[pos]
        if d.mhs[i] > d.kapasitas[r]:
            return False
        for j in per_slot.get(self.slot_of[pos], ()):
            if self.ruang_of[ind[j]] == r or d.dosen[j] == d.dosen[i] \
                    or (d.kelompok[j] & d.kelompok[i]):
                return False
        return True

    def perbaiki(self, ind, maks_coba=12):
        """Repair operator: sesi yang terlibat bentrok dipindah ke posisi acak yang
        tidak menimbulkan bentrok baru. Dari beberapa kandidat layak dipilih yang biaya
        lunaknya paling kecil. Mengubah ind di tempat dan mengembalikannya."""
        d = self.d
        slot_of, ruang_of = self.slot_of, self.ruang_of
        per_slot = {}
        bermasalah = set()
        for i, pos in enumerate(ind):
            if d.mhs[i] > d.kapasitas[ruang_of[pos]]:
                bermasalah.add(i)
            per_slot.setdefault(slot_of[pos], []).append(i)
        for lst in per_slot.values():
            n = len(lst)
            if n < 2:
                continue
            for a in range(n):
                i = lst[a]
                for b in range(a + 1, n):
                    j = lst[b]
                    if ruang_of[ind[i]] == ruang_of[ind[j]] or d.dosen[i] == d.dosen[j] \
                            or (d.kelompok[i] & d.kelompok[j]):
                        bermasalah.add(j)
        if not bermasalah:
            return ind
        urutan = list(bermasalah)
        random.shuffle(urutan)
        for i in urutan:
            per_slot[slot_of[ind[i]]].remove(i)
            if not self._layak(i, ind[i], per_slot, ind):
                terbaik, biaya_terbaik = None, None
                for _ in range(maks_coba):
                    pos = random.randrange(self.n_pos)
                    if self._layak(i, pos, per_slot, ind):
                        b = self.biaya_lokal[i][pos]
                        if biaya_terbaik is None or b < biaya_terbaik:
                            terbaik, biaya_terbaik = pos, b
                if terbaik is not None:
                    ind[i] = terbaik
            per_slot.setdefault(slot_of[ind[i]], []).append(i)
        return ind


# ---------------------------------------------------------------------------
# AG UAS
# ---------------------------------------------------------------------------
def _hasil(penilai, seed, ind, riw_pen, riw_rata, riw_keras, gen_valid, t0, n_eval):
    r = penilai.nilai(ind)
    return {
        "seed": seed,
        "individu": ind,
        "keras": r[0], "s1": r[1], "s2": r[2], "s3": r[3],
        "lunak": penilai.lunak_berbobot(r),
        "penalti": penilai.w_keras * r[0] + penilai.lunak_berbobot(r),
        "valid": r[0] == 0,
        "generasi_valid": gen_valid,
        "riwayat_penalti": riw_pen,
        "riwayat_rata": riw_rata,
        "riwayat_keras": riw_keras,
        "waktu_detik": time.time() - t0,
        "n_eval": n_eval,
    }


def jalankan_ga_uas(
    penilai, seed, ukuran_pop=100, generasi=150, pc=0.8, pm=0.05, n_elit=2,
    seleksi="turnamen", crossover="uniform",
    repair=True, mutasi_adaptif=True, stagnasi_batas=10, pm_maks=0.2,
    mode_adaptif="individu",
):
    """AG dengan fitness berbobot. Berjalan sebanyak `generasi` generasi (tidak berhenti
    dini) karena kendala lunak masih bisa diperbaiki setelah jadwal valid ditemukan.

    mutasi_adaptif: bila True, mode_adaptif menentukan caranya.
      "individu"  : pm anak = 0,5 x pm bila induk terbaiknya lebih baik dari rata-rata
                    populasi, dan 1,5 x pm (maks pm_maks) bila tidak. Dipilih sebagai bawaan
                    karena pada uji awal (seed 101-108) lebih baik daripada "stagnasi".
      "stagnasi"  : pm naik bertahap saat penalti terbaik tidak membaik selama
                    stagnasi_batas generasi, kembali normal saat membaik."""
    random.seed(seed)
    data = penilai.d
    if not mutasi_adaptif:
        mode_adaptif = None
    fn_sel = ga.SELEKSI[seleksi]
    fn_cx = ga.CROSSOVER[crossover]
    t0 = time.time()

    pop = ga.inisialisasi_populasi(data, ukuran_pop)
    pen = [penilai.penalti(ind) for ind in pop]
    n_eval = ukuran_pop
    riw_pen, riw_rata, riw_keras = [], [], []
    gen_valid = None
    terbaik_sebelumnya = None
    tanpa_perbaikan = 0

    for g in range(generasi + 1):
        urutan = sorted(range(len(pop)), key=lambda i: pen[i])
        terbaik = pen[urutan[0]]
        riw_pen.append(terbaik)
        riw_rata.append(sum(pen) / len(pen))
        keras_terbaik = penilai.nilai(pop[urutan[0]])[0]
        riw_keras.append(keras_terbaik)
        if keras_terbaik == 0 and gen_valid is None:
            gen_valid = g
        if g == generasi:
            break

        # mutasi adaptif: naikkan pm saat populasi stagnan, kembalikan saat membaik
        if terbaik_sebelumnya is not None and terbaik < terbaik_sebelumnya:
            tanpa_perbaikan = 0
        elif terbaik_sebelumnya is not None:
            tanpa_perbaikan += 1
        terbaik_sebelumnya = terbaik
        pm_eff = pm
        if mutasi_adaptif and mode_adaptif == "stagnasi" and tanpa_perbaikan >= stagnasi_batas:
            pm_eff = min(pm_maks, pm * (1 + tanpa_perbaikan / stagnasi_batas))

        fits = [penilai.fitness_dari_penalti(p) for p in pen]
        peta = {tuple(ind): p for ind, p in zip(pop, pen)} if mode_adaptif == "individu" else None
        rata_gen = riw_rata[-1]
        pop_baru = [pop[i][:] for i in urutan[:n_elit]]
        pen_baru = [pen[i] for i in urutan[:n_elit]]
        while len(pop_baru) < ukuran_pop:
            o1 = fn_sel(pop, fits)
            o2 = fn_sel(pop, fits)
            if random.random() < pc:
                a1, a2 = fn_cx(o1, o2)
            else:
                a1, a2 = o1, o2
            pm_anak = pm_eff
            if mode_adaptif == "individu":
                # induk yang lebih baik dari rata-rata dilindungi (pm kecil), induk buruk dieksplorasi
                p_induk = min(peta[tuple(o1)], peta[tuple(o2)])
                pm_anak = pm * 0.5 if p_induk <= rata_gen else min(pm_maks, pm * 1.5)
            for anak in (a1, a2):
                if len(pop_baru) >= ukuran_pop:
                    break
                anak = ga.mutasi_acak(anak, pm_anak, data)
                if repair:
                    penilai.perbaiki(anak)
                pop_baru.append(anak)
                pen_baru.append(penilai.penalti(anak))
                n_eval += 1
        pop, pen = pop_baru, pen_baru

    idx = min(range(len(pop)), key=lambda i: pen[i])
    return _hasil(penilai, seed, pop[idx], riw_pen, riw_rata, riw_keras, gen_valid, t0, n_eval)


def jalankan_ga_uts(penilai, seed, ukuran_pop=100, generasi=150, pc=0.8, pm=0.05,
                    n_elit=2, seleksi="turnamen", crossover="uniform"):
    """Pembanding: AG versi UTS (fitness hanya kendala keras, tanpa repair dan mutasi
    adaptif). Hasil akhirnya dinilai ulang dengan penilai UAS agar adil."""
    t0 = time.time()
    h = ga.jalankan_ga(penilai.d, seed, ukuran_pop=ukuran_pop, generasi=generasi, pc=pc,
                       pm=pm, n_elit=n_elit, seleksi=seleksi, crossover=crossover,
                       berhenti_saat_valid=False)
    ind = h["individu"]
    riw = [penilai.penalti(ind)] * (generasi + 1)  # riwayat penalti UAS tidak dilacak
    return _hasil(penilai, seed, ind, riw, riw, [h["pelanggaran"]] * (generasi + 1),
                  h["generasi_valid"], t0, ukuran_pop * (generasi + 1))


# ---------------------------------------------------------------------------
# PEMBANDING: Simulated Annealing dan Hill Climbing
# ---------------------------------------------------------------------------
def _cari_lokal(penilai, seed, n_eval, suhu_awal, suhu_akhir, catat_tiap):
    random.seed(seed)
    data = penilai.d
    t0 = time.time()
    ind = ga.buat_individu(data)
    pen = penilai.penalti(ind)
    terbaik, pen_terbaik = ind[:], pen
    riw_pen, riw_keras = [pen_terbaik], [penilai.nilai(terbaik)[0]]
    gen_valid = 0 if riw_keras[0] == 0 else None
    for it in range(1, n_eval):
        i = random.randrange(data.n_sesi)
        lama = ind[i]
        ind[i] = random.randrange(penilai.n_pos)
        baru = penilai.penalti(ind)
        if suhu_awal <= 0:
            terima = baru <= pen  # hill climbing
        else:
            t = suhu_awal * (suhu_akhir / suhu_awal) ** (it / n_eval)
            terima = baru <= pen or random.random() < math.exp((pen - baru) / t)
        if terima:
            pen = baru
            if pen < pen_terbaik:
                terbaik, pen_terbaik = ind[:], pen
        else:
            ind[i] = lama
        if it % catat_tiap == 0:
            riw_pen.append(pen_terbaik)
            k = penilai.nilai(terbaik)[0]
            riw_keras.append(k)
            if k == 0 and gen_valid is None:
                gen_valid = it // catat_tiap
    return _hasil(penilai, seed, terbaik, riw_pen, riw_pen, riw_keras, gen_valid, t0, n_eval)


def jalankan_sa(penilai, seed, n_eval=15000, suhu_awal=30.0, suhu_akhir=0.1, catat_tiap=100):
    return _cari_lokal(penilai, seed, n_eval, suhu_awal, suhu_akhir, catat_tiap)


def jalankan_hc(penilai, seed, n_eval=15000, catat_tiap=100):
    return _cari_lokal(penilai, seed, n_eval, 0.0, 0.0, catat_tiap)


# ---------------------------------------------------------------------------
# RINGKASAN
# ---------------------------------------------------------------------------
def ringkas_banyak(hasil_run):
    pen = [h["penalti"] for h in hasil_run]
    lun = [h["lunak"] for h in hasil_run]
    valid = [h for h in hasil_run if h["valid"]]
    gv = [h["generasi_valid"] for h in hasil_run if h["generasi_valid"] is not None]
    return {
        "run": len(hasil_run),
        "valid": f"{len(valid)}/{len(hasil_run)}",
        "penalti_rata2": statistics.mean(pen),
        "penalti_sd": statistics.stdev(pen) if len(pen) > 1 else 0.0,
        "lunak_rata2": statistics.mean(lun),
        "lunak_sd": statistics.stdev(lun) if len(lun) > 1 else 0.0,
        "gen_valid_rata2": statistics.mean(gv) if gv else None,
        "waktu_rata2": statistics.mean(h["waktu_detik"] for h in hasil_run),
    }
