# Penjadwalan Kuliah dengan Algoritma Genetika (Tahap UTS)

Proyek kelompok mata kuliah Algoritma Genetik. Sistem membuat jadwal kuliah tanpa bentrok
untuk data Semester V dan VII dari Jadwal Khusus TI UPR Ganjil 2026/2027.
Semua operator AG ditulis sendiri (tanpa DEAP atau PyGAD).

## Struktur folder

```
penjadwalan_ag/
  data/mata_kuliah.csv   data 19 sesi kuliah
  data/ruang.csv         5 ruang dan kapasitasnya
  ga_penjadwalan.py      program utama (data, fitness, operator, evolusi, output)
  app.py                 antarmuka Streamlit
  JALANKAN_APLIKASI.bat  pembuka aplikasi dengan klik dua kali (Windows)
  test_fitness.py        unit test fungsi fitness
  requirements.txt
  hasil/                 dibuat otomatis saat program dijalankan
```

## Aplikasi Streamlit

**Cara paling mudah (Windows):** klik dua kali `JALANKAN_APLIKASI.bat`. File ini memasang library
yang dibutuhkan lalu membuka aplikasi di browser. Python harus sudah terpasang
(python.org, centang "Add Python to PATH"). Jangan tutup jendela hitamnya selama aplikasi dipakai.

**Lewat terminal:**

```bash
pip install -r requirements.txt
streamlit run app.py
```

Browser akan terbuka otomatis (alamat bawaan `http://localhost:8501`). Di sidebar kamu bisa
mengunggah CSV sendiri (opsional), mengatur parameter AG, memilih seleksi dan crossover,
lalu klik **Jalankan AG**. Halaman menampilkan metrik, grafik konvergensi, jadwal per hari,
dan tombol unduh CSV dan Excel. Isi "Jumlah run" dengan 10 atau lebih untuk mendapat rekap
pengujian.

## Cara menjalankan lewat terminal

```bash
pip install -r requirements.txt

# 10 run dengan seed 1-10 (seleksi turnamen + crossover uniform)
python ga_penjadwalan.py

# pilih operator lain
python ga_penjadwalan.py --seleksi roulette --crossover satu_titik

# bandingkan 4 kombinasi seleksi x crossover
python ga_penjadwalan.py --bandingkan

# skenario lebih sulit supaya grafik konvergensi terlihat jelas
python ga_penjadwalan.py --pop 20 --pm 0.02 --elit 1

# jalankan unit test
python -m unittest test_fitness -v
```

Opsi lain: `--runs`, `--pop`, `--generasi`, `--pc`, `--pm`, `--elit`,
`--tanpa-berhenti-dini`, `--out`. Lihat `python ga_penjadwalan.py --help`.

## Keluaran (folder `hasil/`)

| File | Isi |
|---|---|
| `rekap_run.csv` | fitness terbaik, rata-rata, dan generasi solusi valid pertama per run |
| `jadwal_terbaik.csv` | jadwal terbaik, satu baris per sesi |
| `jadwal_terbaik.xlsx` | sheet "Jadwal Hari x Slot" dan sheet "Daftar Sesi" |
| `grafik_konvergensi.png` | konvergensi run terbaik dan semua run |
| `perbandingan_operator.csv` | hanya muncul bila memakai `--bandingkan` |

## Rancangan singkat

- **Kromosom:** list integer sepanjang 19 gen. Gen ke-i adalah posisi sesi ke-i,
  dikodekan `slot * jumlah_ruang + ruang` (slot 0-24 = 5 hari x 5 slot).
- **Fitness:** `1 / (1 + total pelanggaran kendala keras)`. Nilai 1.0 berarti jadwal valid.
- **Kendala keras:** dosen tidak mengajar dua sesi di slot sama, ruang tidak dipakai dua
  sesi di slot sama, kelompok mahasiswa tidak bentrok, kapasitas ruang mencukupi.
- **Operator:** inisialisasi acak, seleksi roulette wheel dan turnamen (k = 3),
  crossover satu titik dan uniform, mutasi acak per gen, elitisme.
- **Parameter awal:** populasi 100, maksimum 500 generasi, pc 0,8, pm 0,05, elit 2.

## Asumsi data (wajib ditulis di laporan)

1. Satu mata kuliah pada satu kelas dihitung satu sesi, dan semua sesi menempati satu slot
   walau SKS-nya berbeda.
2. Dosen yang dipakai adalah kolom koordinator. Dosen pendamping belum dimasukkan.
3. Pancasila tidak punya kelas A atau B, jadi dianggap milik kelompok V-A dan V-B sekaligus.
4. Jumlah mahasiswa per kelas dan kapasitas ruang tidak ada di jadwal asli. Angka di file
   CSV hanya perkiraan sementara, **ganti dengan data sebenarnya atau tulis sebagai asumsi**.
5. Slot ke-5 (17.00-19.30) adalah tambahan agar jumlah slot per hari menjadi 5.
6. Kendala lunak (preferensi waktu dosen, jeda sesi mahasiswa) hanya didefinisikan di
   laporan dan belum dimasukkan ke fitness. Itu bagian pengembangan UAS.

## Pembagian peran dan file yang relevan

| Peran | Bagian utama |
|---|---|
| Ketua / Analis Masalah | `data/*.csv`, bab Pemodelan Masalah |
| Programmer Inti AG | operator dan `jalankan_ga` di `ga_penjadwalan.py` |
| Programmer Fitness & Validasi | `rincian_pelanggaran`, `fitness`, `test_fitness.py` |
| Analis Eksperimen | `jalankan_banyak`, `rekap_run`, `plot_konvergensi`, `--bandingkan` |
| Penulis & Presenter | laporan, slide, README ini |

Antarmuka (`app.py`) hanya memanggil fungsi di `ga_penjadwalan.py`, jadi hasilnya sama
dengan menjalankan lewat terminal atau notebook.
