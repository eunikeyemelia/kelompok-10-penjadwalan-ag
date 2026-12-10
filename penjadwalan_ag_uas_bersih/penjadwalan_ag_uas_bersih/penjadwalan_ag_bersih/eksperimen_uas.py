"""
Skrip eksperimen UAS (dapat direproduksi).

    python eksperimen_uas.py            # eksperimen penuh (sekitar 10-15 menit)
    python eksperimen_uas.py --cepat    # uji cepat untuk memastikan skrip berjalan

Tahapan:
  1. Skrining parameter : populasi x pc x pm x seleksi, 5 run per konfigurasi (seed 201-205),
                          untuk AG berbobot polos (a) dan AG UAS lengkap (b)
  2. Final              : 3 konfigurasi teratas, 30 run (seed 1-30)
  3. Ablasi             : efek repair dan mutasi adaptif pada konfigurasi terbaik (3) dan
                          pada konfigurasi awal pop 100, pc 0,8, pm 0,05 (3b), 30 run
  4. Pembanding         : AG UTS, AG UAS, Simulated Annealing, Hill Climbing, 30 run,
                          anggaran evaluasi sama; uji Mann-Whitney U (Wilcoxon rank-sum)
Semua keluaran disimpan di folder hasil_uas/.
"""
import argparse
import itertools
import os
import statistics
import sys
import time

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import ga_penjadwalan as ga
import ga_uas as u

GENERASI = 150
SEED_SKRINING = range(201, 206)
SEED_FINAL = range(1, 31)

POP = [50, 100, 200]
PC = [0.6, 0.8, 0.9]
PM = [0.01, 0.05, 0.1]
SELEKSI = ["turnamen", "roulette"]
KONFIGURASI_AWAL = dict(ukuran_pop=100, pc=0.8, pm=0.05, seleksi="turnamen")


def log(*a):
    print(*a, flush=True)


def baris_ringkas(nama, hasil, **ekstra):
    r = u.ringkas_banyak(hasil)
    return {"nama": nama, **ekstra, **r}


def jalankan_konfigurasi(penilai, seeds, **kw):
    return [u.jalankan_ga_uas(penilai, s, generasi=GENERASI, **kw) for s in seeds]


def skrining(penilai, cepat, out, varian=None, nama_file="1_skrining_parameter.csv"):
    varian = varian or {}
    grid = list(itertools.product(POP, PC, PM, SELEKSI))
    if cepat:
        grid = [g for g in grid if g[0] == 50 and g[1] == 0.8]
    seeds = list(SEED_SKRINING)[: 2 if cepat else 5]
    baris = []
    t0 = time.time()
    for k, (pop, pc, pm, sel) in enumerate(grid, 1):
        hasil = jalankan_konfigurasi(penilai, seeds, ukuran_pop=pop, pc=pc, pm=pm,
                                     seleksi=sel, **varian)
        baris.append(baris_ringkas(f"pop{pop}_pc{pc}_pm{pm}_{sel}", hasil,
                                   ukuran_pop=pop, pc=pc, pm=pm, seleksi=sel))
        if k % 6 == 0 or k == len(grid):
            log(f"  skrining {k}/{len(grid)} ({time.time() - t0:.0f} detik)")
    df = pd.DataFrame(baris)
    df["_p"] = df["penalti_rata2"].round(2)
    df = df.sort_values(["_p", "waktu_rata2"]).drop(columns="_p").reset_index(drop=True)
    df.to_csv(os.path.join(out, nama_file), index=False)
    return df


def final(penilai, df_skrining, cepat, out):
    seeds = list(SEED_FINAL)[: 3 if cepat else 30]
    baris, semua = [], {}
    for _, r in df_skrining.head(3).iterrows():
        kw = dict(ukuran_pop=int(r["ukuran_pop"]), pc=float(r["pc"]), pm=float(r["pm"]),
                  seleksi=r["seleksi"])
        hasil = jalankan_konfigurasi(penilai, seeds, **kw)
        semua[r["nama"]] = (kw, hasil)
        baris.append(baris_ringkas(r["nama"], hasil, **kw))
        log(f"  final {r['nama']}: penalti {baris[-1]['penalti_rata2']:.2f}")
    df = pd.DataFrame(baris)
    df["_p"] = df["penalti_rata2"].round(2)
    df = df.sort_values(["_p", "waktu_rata2"]).drop(columns="_p").reset_index(drop=True)
    df.to_csv(os.path.join(out, "2_final_30run_top3.csv"), index=False)
    return df, semua


def ablasi(penilai, kw, cepat, out, nama_file="3_ablasi_operator.csv"):
    seeds = list(SEED_FINAL)[: 3 if cepat else 30]
    varian = {
        "AG berbobot polos": dict(repair=False, mutasi_adaptif=False),
        "+ repair": dict(repair=True, mutasi_adaptif=False),
        "+ mutasi adaptif": dict(repair=False, mutasi_adaptif=True),
        "+ repair + mutasi adaptif": dict(repair=True, mutasi_adaptif=True),
    }
    baris, semua = [], {}
    for nama, v in varian.items():
        hasil = jalankan_konfigurasi(penilai, seeds, **kw, **v)
        semua[nama] = hasil
        baris.append(baris_ringkas(nama, hasil))
        log(f"  ablasi {nama}: penalti {baris[-1]['penalti_rata2']:.2f}")
    pd.DataFrame(baris).to_csv(os.path.join(out, nama_file), index=False)
    return semua


def eval_hingga_valid(h, langkah):
    return None if h["generasi_valid"] is None else h["generasi_valid"] * langkah


def pembanding(penilai, kw, cepat, out):
    seeds = list(SEED_FINAL)[: 3 if cepat else 30]
    pop = kw["ukuran_pop"]
    anggaran = pop * (GENERASI + 1)
    metode = {
        "AG versi UTS": (lambda s: u.jalankan_ga_uts(penilai, s, generasi=GENERASI, **kw), pop),
        "AG UAS (terbaik)": (lambda s: u.jalankan_ga_uas(penilai, s, generasi=GENERASI, **kw), pop),
        "Simulated Annealing": (lambda s: u.jalankan_sa(penilai, s, n_eval=anggaran), 100),
        "Hill Climbing": (lambda s: u.jalankan_hc(penilai, s, n_eval=anggaran), 100),
    }
    hasil, baris, per_run = {}, [], []
    for nama, (fn, langkah) in metode.items():
        hasil[nama] = [fn(s) for s in seeds]
        r = baris_ringkas(nama, hasil[nama], anggaran_evaluasi=anggaran)
        ev = [eval_hingga_valid(h, langkah) for h in hasil[nama]]
        ev = [e for e in ev if e is not None]
        r["evaluasi_hingga_valid_rata2"] = statistics.mean(ev) if ev else None
        r["s1_rata2"] = statistics.mean(h["s1"] for h in hasil[nama])
        r["s2_rata2"] = statistics.mean(h["s2"] for h in hasil[nama])
        r["s3_rata2"] = statistics.mean(h["s3"] for h in hasil[nama])
        baris.append(r)
        for h in hasil[nama]:
            per_run.append({"metode": nama, "seed": h["seed"], "keras": h["keras"],
                            "s1": h["s1"], "s2": h["s2"], "s3": h["s3"],
                            "penalti": h["penalti"], "waktu_detik": h["waktu_detik"]})
        log(f"  pembanding {nama}: penalti {r['penalti_rata2']:.2f}, "
            f"waktu {r['waktu_rata2']:.2f} detik")
    # penalti terbaik (rata-rata run) pada anggaran evaluasi yang lebih kecil
    anggaran_uji = [b for b in (1000, 2500, 5000, 10000) if b < anggaran] + [anggaran]
    per_anggaran = []
    for nama, (fn, langkah) in metode.items():
        if nama == "AG versi UTS":
            continue
        runs = hasil[nama]
        lg = langkah if langkah != pop else pop
        baris_a = {"metode": nama}
        for b in anggaran_uji:
            idx = min(len(runs[0]["riwayat_penalti"]) - 1, b // lg)
            baris_a[f"penalti_{b}_eval"] = statistics.mean(h["riwayat_penalti"][idx] for h in runs)
        per_anggaran.append(baris_a)
    pd.DataFrame(per_anggaran).to_csv(os.path.join(out, "6_penalti_per_anggaran.csv"), index=False)
    pd.DataFrame(baris).to_csv(os.path.join(out, "4_pembanding_metode.csv"), index=False)
    pd.DataFrame(per_run).to_csv(os.path.join(out, "4_pembanding_per_run.csv"), index=False)

    # uji statistik: AG UAS dibandingkan dengan tiap metode lain (penalti akhir)
    from scipy.stats import mannwhitneyu

    acuan = [h["penalti"] for h in hasil["AG UAS (terbaik)"]]
    uji = []
    for nama in metode:
        if nama == "AG UAS (terbaik)":
            continue
        lain = [h["penalti"] for h in hasil[nama]]
        if len(set(acuan + lain)) == 1:
            p = 1.0
        else:
            try:
                p = float(mannwhitneyu(acuan, lain, alternative="two-sided").pvalue)
            except ValueError:
                p = 1.0
        uji.append({"pembanding": nama, "rata2_AG_UAS": statistics.mean(acuan),
                    "rata2_pembanding": statistics.mean(lain), "p_value": p,
                    "berbeda_nyata_5persen": p < 0.05})
    pd.DataFrame(uji).to_csv(os.path.join(out, "5_uji_statistik.csv"), index=False)
    return hasil, anggaran


def grafik(hasil_pemb, hasil_abl, out):
    # konvergensi: rata-rata penalti terbaik terhadap jumlah evaluasi
    fig, ax = plt.subplots(figsize=(8, 4.8))
    langkah = {"AG UAS (terbaik)": None, "Simulated Annealing": 100, "Hill Climbing": 100}
    for nama, runs in hasil_pemb.items():
        if nama == "AG versi UTS":
            continue
        pjg = min(len(h["riwayat_penalti"]) for h in runs)
        rata = [statistics.mean(h["riwayat_penalti"][k] for h in runs) for k in range(pjg)]
        lg = langkah[nama] or (runs[0]["n_eval"] // (pjg - 1))
        ax.plot([k * lg for k in range(pjg)], rata, label=nama, linewidth=1.8)
    ax.set_yscale("symlog", linthresh=1)
    ax.set_xlabel("Jumlah evaluasi fitness")
    ax.set_ylabel("Penalti terbaik (rata-rata run, skala symlog)")
    ax.set_title("Konvergensi penalti terbobot")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(out, "grafik_konvergensi_pembanding.png"), dpi=150)
    plt.close(fig)

    # sebaran penalti akhir tiap metode
    fig, ax = plt.subplots(figsize=(8, 4.5))
    nama = list(hasil_pemb)
    ax.boxplot([[h["penalti"] for h in hasil_pemb[n]] for n in nama], tick_labels=nama)
    ax.set_ylabel("Penalti akhir")
    ax.set_title("Sebaran penalti akhir (30 run)")
    ax.grid(alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(os.path.join(out, "grafik_sebaran_penalti.png"), dpi=150)
    plt.close(fig)

    # ablasi: konvergensi per generasi
    fig, ax = plt.subplots(figsize=(8, 4.8))
    for nama, runs in hasil_abl.items():
        pjg = len(runs[0]["riwayat_penalti"])
        rata = [statistics.mean(h["riwayat_penalti"][k] for h in runs) for k in range(pjg)]
        ax.plot(range(pjg), rata, label=nama, linewidth=1.8)
    ax.set_yscale("symlog", linthresh=1)
    ax.set_xlabel("Generasi")
    ax.set_ylabel("Penalti terbaik (rata-rata run, skala symlog)")
    ax.set_title("Pengaruh repair dan mutasi adaptif")
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(os.path.join(out, "grafik_ablasi_operator.png"), dpi=150)
    plt.close(fig)


def jadwal_terbaik(penilai, hasil_pemb, out):
    runs = hasil_pemb["AG UAS (terbaik)"]
    terbaik = min(runs, key=lambda h: (h["penalti"], h["waktu_detik"]))
    df = ga.dekode_jadwal(terbaik["individu"], penilai.d)
    grid = ga.tabel_hari_x_slot(df)
    df.to_csv(os.path.join(out, "jadwal_terbaik_uas.csv"), index=False)
    ga.simpan_excel(df, grid, os.path.join(out, "jadwal_terbaik_uas.xlsx"))
    log(f"  jadwal terbaik: seed {terbaik['seed']}, keras {terbaik['keras']}, "
        f"S1 {terbaik['s1']}, S2 {terbaik['s2']}, S3 {terbaik['s3']}")


def main():
    ap = argparse.ArgumentParser(description="Eksperimen UAS penjadwalan kuliah")
    ap.add_argument("--cepat", action="store_true", help="uji cepat dengan run lebih sedikit")
    ap.add_argument("--data", default="data_uas/mata_kuliah.csv")
    ap.add_argument("--ruang", default="data_uas/ruang.csv")
    ap.add_argument("--pref", default="data_uas/preferensi_dosen.csv")
    ap.add_argument("--out", default="hasil_uas")
    ap.add_argument("--tambahan", action="store_true",
                    help="hanya jalankan ablasi pada konfigurasi awal (pop 100, pc 0,8, pm 0,05)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    data = ga.muat_data(a.data, a.ruang)
    penilai = u.Penilai(data, u.muat_preferensi(a.pref))
    log(f"Data: {data.n_sesi} sesi, {len(set(data.dosen))} dosen, {data.n_ruang} ruang, "
        f"{ga.N_SLOT} slot. Bobot: keras {u.BOBOT_KERAS}, S1 {u.BOBOT_S1}, "
        f"S2 {u.BOBOT_S2}, S3 {u.BOBOT_S3}")

    t0 = time.time()
    if a.tambahan:
        log("Ablasi tambahan pada konfigurasi awal")
        ablasi(penilai, KONFIGURASI_AWAL, a.cepat, a.out, "3b_ablasi_operator_konfigurasi_awal.csv")
        return
    log("[1/4] Skrining parameter (a: AG berbobot polos, b: AG UAS lengkap)")
    skrining(penilai, a.cepat, a.out, dict(repair=False, mutasi_adaptif=False),
             "1a_skrining_parameter_AG_polos.csv")
    df_s = skrining(penilai, a.cepat, a.out, {}, "1b_skrining_parameter_AG_UAS.csv")
    log("[2/4] Final konfigurasi teratas")
    df_f, _ = final(penilai, df_s, a.cepat, a.out)
    terbaik = df_f.iloc[0]
    kw = dict(ukuran_pop=int(terbaik["ukuran_pop"]), pc=float(terbaik["pc"]),
              pm=float(terbaik["pm"]), seleksi=terbaik["seleksi"])
    log(f"  konfigurasi terbaik: {kw}")
    log("[3/4] Ablasi operator")
    hasil_abl = ablasi(penilai, kw, a.cepat, a.out)
    log("[3b/4] Ablasi operator pada konfigurasi awal")
    ablasi(penilai, KONFIGURASI_AWAL, a.cepat, a.out, "3b_ablasi_operator_konfigurasi_awal.csv")
    log("[4/4] Pembanding dan uji statistik")
    hasil_pemb, _ = pembanding(penilai, kw, a.cepat, a.out)
    grafik(hasil_pemb, hasil_abl, a.out)
    jadwal_terbaik(penilai, hasil_pemb, a.out)
    log(f"Selesai dalam {time.time() - t0:.0f} detik. Keluaran ada di '{a.out}/'")


if __name__ == "__main__":
    sys.exit(main())
