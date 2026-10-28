"""
Algoritma Genetika untuk Penjadwalan Kuliah (Tahap UTS)
-------------------------------------------------------
Semua operator genetika ditulis sendiri (tanpa DEAP/PyGAD).

Representasi kromosom:
    Kromosom = list integer sepanjang jumlah sesi.
    Gen ke-i = posisi sesi ke-i, dikodekan sebagai  slot * N_RUANG + ruang
    (slot 0..24 = 5 hari x 5 slot, ruang 0..4).

Fitness:
    fitness = 1 / (1 + total_pelanggaran_kendala_keras)
    fitness = 1.0 berarti jadwal valid (tanpa bentrok).

Cara pakai (contoh):
    python ga_penjadwalan.py                       # 10 run, turnamen + uniform
    python ga_penjadwalan.py --seleksi roulette --crossover satu_titik
    python ga_penjadwalan.py --bandingkan          # bandingkan 4 kombinasi operator
"""
import argparse
import csv
import os
import random
import statistics
import time
from dataclasses import dataclass

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

# ---------------------------------------------------------------------------
# KONFIGURASI WAKTU (silakan sesuaikan, jelaskan di laporan)
# ---------------------------------------------------------------------------
HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat"]
JAM_SLOT = [
    "07.00-09.30",
    "09.30-12.00",
    "12.00-14.30",
    "14.30-17.00",
    "17.00-19.30",  # slot ke-5: asumsi tambahan, tidak ada di jadwal asli
]
N_HARI = len(HARI)
N_SLOT_PER_HARI = len(JAM_SLOT)
N_SLOT = N_HARI * N_SLOT_PER_HARI  # 25 slot waktu


# ---------------------------------------------------------------------------
# 1. DATA
# ---------------------------------------------------------------------------
@dataclass
class Data:
    nama: list        # nama mata kuliah per sesi
    dosen: list       # dosen per sesi
    kelompok: list    # himpunan kelompok mahasiswa per sesi, mis. {"V-A", "V-B"}
    mhs: list         # jumlah mahasiswa per sesi
    ruang: list       # nama ruang
    kapasitas: list   # kapasitas tiap ruang

    @property
    def n_sesi(self):
        return len(self.nama)

    @property
    def n_ruang(self):
        return len(self.ruang)

    @property
    def n_posisi(self):
        """Jumlah nilai yang mungkin untuk satu gen (slot x ruang)."""
        return N_SLOT * self.n_ruang


def muat_data(path_mk="data/mata_kuliah.csv", path_ruang="data/ruang.csv"):
    nama, dosen, kelompok, mhs = [], [], [], []
    with open(path_mk, newline="", encoding="utf-8") as f:
        for baris in csv.DictReader(f):
            nama.append(baris["mata_kuliah"])
            dosen.append(baris["dosen"])
            kelompok.append(set(baris["kelompok"].split(";")))
            mhs.append(int(baris["jumlah_mhs"]))
    ruang, kapasitas = [], []
    with open(path_ruang, newline="", encoding="utf-8") as f:
        for baris in csv.DictReader(f):
            ruang.append(baris["ruang"])
            kapasitas.append(int(baris["kapasitas"]))
    return Data(nama, dosen, kelompok, mhs, ruang, kapasitas)


# ---------------------------------------------------------------------------
# 2. FUNGSI FITNESS (kendala keras)
# ---------------------------------------------------------------------------
def rincian_pelanggaran(ind, data):
    """Mengembalikan jumlah pelanggaran per jenis: (dosen, ruang, kelompok, kapasitas)."""
    p_dosen = p_ruang = p_kelompok = p_kapasitas = 0
    per_slot = {}  # slot -> daftar (indeks sesi, indeks ruang)

    for i, gen in enumerate(ind):
        slot, r = divmod(gen, data.n_ruang)
        if data.mhs[i] > data.kapasitas[r]:
            p_kapasitas += 1
        per_slot.setdefault(slot, []).append((i, r))

    # hanya sesi pada slot yang sama yang bisa bentrok
    for sesi in per_slot.values():
        for a in range(len(sesi)):
            i, ri = sesi[a]
            for b in range(a + 1, len(sesi)):
                j, rj = sesi[b]
                if ri == rj:
                    p_ruang += 1
                if data.dosen[i] == data.dosen[j]:
                    p_dosen += 1
                if data.kelompok[i] & data.kelompok[j]:  # irisan tidak kosong
                    p_kelompok += 1
    return p_dosen, p_ruang, p_kelompok, p_kapasitas


def hitung_pelanggaran(ind, data):
    return sum(rincian_pelanggaran(ind, data))


def fitness(ind, data):
    return 1.0 / (1.0 + hitung_pelanggaran(ind, data))


# ---------------------------------------------------------------------------
# 3. OPERATOR GENETIKA
# ---------------------------------------------------------------------------
def buat_individu(data):
    return [random.randrange(data.n_posisi) for _ in range(data.n_sesi)]


def inisialisasi_populasi(data, ukuran):
    return [buat_individu(data) for _ in range(ukuran)]


def seleksi_roulette(pop, fits):
    """Roulette wheel: peluang terpilih proporsional dengan fitness."""
    total = sum(fits)
    batas = random.uniform(0, total)
    kumulatif = 0.0
    for ind, f in zip(pop, fits):
        kumulatif += f
        if kumulatif >= batas:
            return ind[:]
    return pop[-1][:]


def seleksi_turnamen(pop, fits, k=3):
    """Turnamen: ambil k individu acak, pilih yang fitness-nya tertinggi."""
    calon = random.sample(range(len(pop)), k)
    terbaik = max(calon, key=lambda idx: fits[idx])
    return pop[terbaik][:]


def crossover_satu_titik(a, b):
    titik = random.randint(1, len(a) - 1)
    return a[:titik] + b[titik:], b[:titik] + a[titik:]


def crossover_uniform(a, b):
    anak1, anak2 = [], []
    for ga, gb in zip(a, b):
        if random.random() < 0.5:
            anak1.append(ga)
            anak2.append(gb)
        else:
            anak1.append(gb)
            anak2.append(ga)
    return anak1, anak2


def mutasi_acak(ind, pm, data):
    """Tiap gen diganti posisi acak baru dengan probabilitas pm."""
    return [
        random.randrange(data.n_posisi) if random.random() < pm else gen
        for gen in ind
    ]


SELEKSI = {"roulette": seleksi_roulette, "turnamen": seleksi_turnamen}
CROSSOVER = {"satu_titik": crossover_satu_titik, "uniform": crossover_uniform}


# ---------------------------------------------------------------------------
# 4. LOOP EVOLUSI
# ---------------------------------------------------------------------------
def jalankan_ga(
    data,
    seed,
    ukuran_pop=100,
    generasi=500,
    pc=0.8,
    pm=0.05,
    n_elit=2,
    seleksi="turnamen",
    crossover="uniform",
    berhenti_saat_valid=True,
):
    random.seed(seed)
    fn_seleksi = SELEKSI[seleksi]
    fn_crossover = CROSSOVER[crossover]
    t0 = time.time()

    pop = inisialisasi_populasi(data, ukuran_pop)
    riwayat_terbaik, riwayat_rata = [], []
    generasi_valid = None

    for gen in range(generasi + 1):
        fits = [fitness(ind, data) for ind in pop]
        urutan = sorted(range(len(pop)), key=lambda i: fits[i], reverse=True)
        terbaik = fits[urutan[0]]
        riwayat_terbaik.append(terbaik)
        riwayat_rata.append(sum(fits) / len(fits))

        if terbaik == 1.0 and generasi_valid is None:
            generasi_valid = gen
        if (berhenti_saat_valid and generasi_valid is not None) or gen == generasi:
            break

        # elitisme: salin individu terbaik langsung ke generasi berikutnya
        pop_baru = [pop[i][:] for i in urutan[:n_elit]]

        # sisanya dibentuk lewat seleksi, crossover, dan mutasi
        while len(pop_baru) < ukuran_pop:
            ortu1 = fn_seleksi(pop, fits)
            ortu2 = fn_seleksi(pop, fits)
            if random.random() < pc:
                anak1, anak2 = fn_crossover(ortu1, ortu2)
            else:
                anak1, anak2 = ortu1, ortu2
            pop_baru.append(mutasi_acak(anak1, pm, data))
            if len(pop_baru) < ukuran_pop:
                pop_baru.append(mutasi_acak(anak2, pm, data))
        pop = pop_baru

    fits = [fitness(ind, data) for ind in pop]
    idx_terbaik = max(range(len(pop)), key=lambda i: fits[i])
    return {
        "seed": seed,
        "individu": pop[idx_terbaik],
        "fitness_terbaik": fits[idx_terbaik],
        "fitness_rata": sum(fits) / len(fits),
        "pelanggaran": hitung_pelanggaran(pop[idx_terbaik], data),
        "generasi_valid": generasi_valid,
        "generasi_berjalan": len(riwayat_terbaik) - 1,
        "riwayat_terbaik": riwayat_terbaik,
        "riwayat_rata": riwayat_rata,
        "waktu_detik": time.time() - t0,
    }


# ---------------------------------------------------------------------------
# 5. OUTPUT: tabel jadwal, CSV/Excel, grafik
# ---------------------------------------------------------------------------
def dekode_jadwal(ind, data):
    """Ubah kromosom menjadi tabel daftar sesi (satu baris per sesi)."""
    baris = []
    for i, gen in enumerate(ind):
        slot, r = divmod(gen, data.n_ruang)
        hari, slot_hari = divmod(slot, N_SLOT_PER_HARI)
        baris.append(
            {
                "hari": HARI[hari],
                "slot": slot_hari + 1,
                "jam": JAM_SLOT[slot_hari],
                "ruang": data.ruang[r],
                "mata_kuliah": data.nama[i],
                "kelompok": "+".join(sorted(data.kelompok[i])),
                "dosen": data.dosen[i],
            }
        )
    df = pd.DataFrame(baris)
    df["_h"] = df["hari"].map({h: k for k, h in enumerate(HARI)})
    df = df.sort_values(["_h", "slot", "ruang"]).drop(columns="_h")
    return df.reset_index(drop=True)


def tabel_hari_x_slot(df):
    """Tabel grid: baris = slot waktu, kolom = hari."""
    grid = pd.DataFrame("", index=JAM_SLOT, columns=HARI)
    for _, r in df.iterrows():
        teks = f"{r['mata_kuliah']} ({r['kelompok']}) | {r['dosen']} | {r['ruang']}"
        sel = grid.at[r["jam"], r["hari"]]
        grid.at[r["jam"], r["hari"]] = (sel + "\n" if sel else "") + teks
    grid.index.name = "Jam"
    return grid


def simpan_excel(df, grid, path):
    from openpyxl.styles import Alignment, Font

    with pd.ExcelWriter(path, engine="openpyxl") as writer:
        grid.to_excel(writer, sheet_name="Jadwal Hari x Slot")
        df.to_excel(writer, sheet_name="Daftar Sesi", index=False)
        ws = writer.sheets["Jadwal Hari x Slot"]
        for baris in ws.iter_rows():
            for sel in baris:
                sel.font = Font(name="Arial", size=10, bold=(sel.row == 1 or sel.column == 1))
                sel.alignment = Alignment(wrap_text=True, vertical="top")
        ws.column_dimensions["A"].width = 14
        for kol in "BCDEF":
            ws.column_dimensions[kol].width = 42
        ws2 = writer.sheets["Daftar Sesi"]
        for baris in ws2.iter_rows():
            for sel in baris:
                sel.font = Font(name="Arial", size=10, bold=(sel.row == 1))
        for kol, lebar in zip("ABCDEFG", [10, 6, 14, 12, 38, 12, 32]):
            ws2.column_dimensions[kol].width = lebar


def plot_konvergensi(hasil_run, path):
    """Grafik konvergensi: run terbaik (detail) dan semua run (tipis)."""
    terbaik = max(hasil_run, key=lambda h: (h["fitness_terbaik"], -h["generasi_berjalan"]))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.2))

    a1.plot(terbaik["riwayat_terbaik"], label="Fitness terbaik", linewidth=2)
    a1.plot(terbaik["riwayat_rata"], label="Fitness rata-rata populasi", linestyle="--")
    a1.set_title(f"Konvergensi run terbaik (seed {terbaik['seed']})")
    a1.set_xlabel("Generasi")
    a1.set_ylabel("Fitness")
    a1.set_ylim(0, 1.05)
    a1.grid(alpha=0.3)
    a1.legend()

    panjang = max(len(h["riwayat_terbaik"]) for h in hasil_run)
    for h in hasil_run:
        r = h["riwayat_terbaik"]
        r = r + [r[-1]] * (panjang - len(r))  # run berhenti dini: lanjutkan nilai akhir
        a2.plot(r, alpha=0.6, linewidth=1)
    a2.set_title(f"Fitness terbaik semua run ({len(hasil_run)} run)")
    a2.set_xlabel("Generasi")
    a2.set_ylabel("Fitness")
    a2.set_ylim(0, 1.05)
    a2.grid(alpha=0.3)

    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return terbaik


# ---------------------------------------------------------------------------
# 6. PENGUJIAN: banyak run dengan seed berbeda
# ---------------------------------------------------------------------------
def jalankan_banyak(data, n_run, **param):
    return [jalankan_ga(data, seed=s, **param) for s in range(1, n_run + 1)]


def rekap_run(hasil_run):
    df = pd.DataFrame(
        [
            {
                "run": k + 1,
                "seed": h["seed"],
                "fitness_terbaik": round(h["fitness_terbaik"], 4),
                "fitness_rata_populasi": round(h["fitness_rata"], 4),
                "pelanggaran": h["pelanggaran"],
                "generasi_valid_pertama": h["generasi_valid"],
                "waktu_detik": round(h["waktu_detik"], 2),
            }
            for k, h in enumerate(hasil_run)
        ]
    )
    return df


def ringkas(hasil_run):
    valid = [h["generasi_valid"] for h in hasil_run if h["generasi_valid"] is not None]
    return {
        "run_valid": f"{len(valid)}/{len(hasil_run)}",
        "fitness_terbaik_rata2": statistics.mean(h["fitness_terbaik"] for h in hasil_run),
        "generasi_valid_rata2": statistics.mean(valid) if valid else None,
        "waktu_rata2_detik": statistics.mean(h["waktu_detik"] for h in hasil_run),
    }


def main():
    ap = argparse.ArgumentParser(description="AG penjadwalan kuliah (UTS)")
    ap.add_argument("--runs", type=int, default=10, help="jumlah run (minimal 10)")
    ap.add_argument("--pop", type=int, default=100)
    ap.add_argument("--generasi", type=int, default=500)
    ap.add_argument("--pc", type=float, default=0.8)
    ap.add_argument("--pm", type=float, default=0.05)
    ap.add_argument("--elit", type=int, default=2)
    ap.add_argument("--seleksi", choices=SELEKSI.keys(), default="turnamen")
    ap.add_argument("--crossover", choices=CROSSOVER.keys(), default="uniform")
    ap.add_argument("--tanpa-berhenti-dini", action="store_true",
                    help="jalankan semua generasi walau solusi valid sudah ditemukan")
    ap.add_argument("--bandingkan", action="store_true",
                    help="bandingkan 4 kombinasi seleksi x crossover")
    ap.add_argument("--data", default="data/mata_kuliah.csv")
    ap.add_argument("--ruang", default="data/ruang.csv")
    ap.add_argument("--out", default="hasil")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    data = muat_data(args.data, args.ruang)
    print(f"Data: {data.n_sesi} sesi, {len(set(data.dosen))} dosen, "
          f"{data.n_ruang} ruang, {N_SLOT} slot waktu")

    param = dict(
        ukuran_pop=args.pop, generasi=args.generasi, pc=args.pc, pm=args.pm,
        n_elit=args.elit, berhenti_saat_valid=not args.tanpa_berhenti_dini,
    )

    if args.bandingkan:
        baris = []
        for sel in SELEKSI:
            for cx in CROSSOVER:
                hasil = jalankan_banyak(data, args.runs, seleksi=sel, crossover=cx, **param)
                r = ringkas(hasil)
                baris.append({"seleksi": sel, "crossover": cx, **r})
                print(f"  {sel:9s} + {cx:10s} -> valid {r['run_valid']}, "
                      f"gen valid rata-rata {r['generasi_valid_rata2']}")
        df = pd.DataFrame(baris)
        df.to_csv(os.path.join(args.out, "perbandingan_operator.csv"), index=False)
        print("\n", df.to_string(index=False))
        return

    hasil = jalankan_banyak(data, args.runs, seleksi=args.seleksi,
                            crossover=args.crossover, **param)
    rekap = rekap_run(hasil)
    rekap.to_csv(os.path.join(args.out, "rekap_run.csv"), index=False)
    print("\nREKAP RUN")
    print(rekap.to_string(index=False))
    print("\nRINGKASAN", ringkas(hasil))

    terbaik = plot_konvergensi(hasil, os.path.join(args.out, "grafik_konvergensi.png"))
    df = dekode_jadwal(terbaik["individu"], data)
    grid = tabel_hari_x_slot(df)
    df.to_csv(os.path.join(args.out, "jadwal_terbaik.csv"), index=False)
    simpan_excel(df, grid, os.path.join(args.out, "jadwal_terbaik.xlsx"))

    print(f"\nJADWAL TERBAIK (seed {terbaik['seed']}, "
          f"fitness {terbaik['fitness_terbaik']:.4f}, pelanggaran {terbaik['pelanggaran']})")
    print(df.to_string(index=False))
    print(f"\nFile tersimpan di folder '{args.out}/'")


if __name__ == "__main__":
    main()
