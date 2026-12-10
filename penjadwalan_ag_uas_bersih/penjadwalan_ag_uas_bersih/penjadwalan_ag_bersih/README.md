# Penjadwalan Kuliah dengan Algoritma Genetika, Tahap UAS

Pengembangan dari versi UTS. Kode dasar UTS (kromosom, seleksi, crossover, mutasi, pembuat tabel
jadwal) tetap ada di `ga_penjadwalan.py` dan dipakai oleh kode UAS, jadi jangan dihapus. Semua
operator AG ditulis sendiri, tanpa DEAP atau PyGAD.

## Yang baru dibanding UTS

| Bagian | UTS | UAS |
|---|---|---|
| Data | 19 sesi (Semester V dan VII) | 49 sesi, seluruh jadwal semester ganjil (I, III, V, VII), 22 dosen, 10 ruang |
| Fitness | hanya kendala keras | berbobot: kendala keras (bobot 100) + kendala lunak S1 (3), S2 (2), S3 (1) |
| Operator | seleksi, crossover, mutasi, elitisme | ditambah repair operator dan mutasi adaptif |
| Pembanding | tidak ada | AG versi UTS, Simulated Annealing, Hill Climbing, uji Mann-Whitney U |
| Aplikasi | antarmuka UTS (tidak disertakan lagi) | `app_uas.py` (pilih algoritma, atur bobot, unggah 3 berkas data) |

## Cara menjalankan

```
pip install -r requirements.txt
python -m unittest test_uas -v                  # 12 test
python eksperimen_uas.py --cepat                # uji cepat (sekitar 30 detik)
python eksperimen_uas.py                        # eksperimen penuh (sekitar 24 menit di Core i5-1235U, RAM 8 GB)
python eksperimen_uas.py --tambahan             # hanya ablasi pada konfigurasi awal
streamlit run app_uas.py                        # aplikasi (Windows: klik JALANKAN_APLIKASI_UAS.bat)
```

Keluaran eksperimen ada di `hasil_uas/`. Angka waktu komputasi bergantung pada komputer,
jadi jalankan ulang di komputer sendiri sebelum dilaporkan.

## File

| File | Isi |
|---|---|
| `data_uas/mata_kuliah.csv`, `ruang.csv`, `preferensi_dosen.csv` | data UAS |
| `ga_penjadwalan.py` | modul dasar dari UTS (kromosom, operator, tabel jadwal), dipakai `ga_uas.py`, jangan dihapus |
| `ga_uas.py` | penilai (keras + lunak), AG UAS, repair, mutasi adaptif, AG UTS sebagai pembanding, SA, HC |
| `eksperimen_uas.py` | skrining parameter, final 30 run, ablasi, pembanding, uji statistik, grafik |
| `app_uas.py` | aplikasi Streamlit tahap UAS |
| `test_uas.py` | 12 unit test fitness berbobot, kendala keras, repair, dan pembaca preferensi |
| `hasil_uas/` | tabel CSV, grafik, dan jadwal terbaik (CSV dan Excel) |

## Model

**Kendala keras (sama dengan UTS):** bentrok dosen, ruang, kelompok mahasiswa (irisan
himpunan), dan kapasitas ruang.

**Kendala lunak:**
- S1, preferensi waktu dosen: 1 pelanggaran per sesi yang jatuh pada hari atau slot yang
  dihindari dosennya.
- S2, jeda panjang: untuk setiap kelompok mahasiswa per hari, tiap slot kosong di antara dua
  sesi berurutan dihitung 1 pelanggaran (satu slot kosong sama dengan jeda 2,5 jam).
- S3, sesi sore: 1 pelanggaran per sesi pada slot ke-5 (17.00-19.30).

**Fitness:** `penalti = 100 x keras + 3 x S1 + 2 x S2 + 1 x S3`, `fitness = 1 / (1 + penalti)`.
Bobot keras dibuat jauh lebih besar supaya satu bentrok selalu lebih mahal daripada kendala
lunak yang realistis, sehingga jadwal valid selalu diutamakan. Bobot lunak 3, 2, 1 mengurutkan
kepentingan: preferensi dosen, jeda mahasiswa, lalu sesi sore. Urutan ini keputusan kelompok
dan dapat diubah dari aplikasi.

**Repair operator:** setelah mutasi, sesi yang terlibat bentrok dipindah ke posisi acak yang
tidak menimbulkan bentrok baru (maksimal 12 percobaan per sesi). Dari kandidat yang layak
dipilih yang biaya lunaknya paling kecil.

**Mutasi adaptif (per individu):** pm anak = 0,5 x pm bila induk terbaiknya lebih baik dari
rata-rata populasi, dan 1,5 x pm (maksimal 0,2) bila tidak. Versi berbasis stagnasi dicoba
lebih dulu dan hasilnya lebih buruk (uji awal seed 101-108), sehingga tidak dipakai.

## Asumsi data (perlu dikonfirmasi)

1. Satu baris jadwal asli dihitung satu sesi; semua sesi menempati satu slot walau SKS berbeda.
2. Dosen yang dipakai adalah koordinator; dosen pendamping belum dimasukkan. Nama dosen
   ditulis tanpa gelar dan "Drs. Jadiaman Parhusip" disatukan.
3. Kelompok mahasiswa: I-A, I-B, III-A, III-B, V-A, V-B, VII. Pancasila (V-A dan V-B),
   Kalkulus I (I-A dan I-B), Bahasa Inggris dan empat kelas Agama (III-A dan III-B) memakai
   himpunan kelompok. Kelas Agama dihitung bentrok satu sama lain (lebih ketat daripada
   kenyataan, karena mahasiswa beda agama sebenarnya tidak berbagi kelas).
4. Jumlah mahasiswa dan kapasitas ruang tidak ada di jadwal asli, angkanya perkiraan:
   35 per kelas, 70 untuk kelas gabungan, 30 untuk Semester VII, 20 per kelas Agama.
   Kapasitas FT3 30, FT4 30, FT5 40, FT6 40, FT7 50, FT8 40, FT9 40, GKTA-LT4 80, GKTA-LT5 80,
   AUDIT 100. Ruang PRIVAT tidak dipakai (ruang khusus kelas Agama Hindu).
5. **Preferensi dosen di `preferensi_dosen.csv` adalah contoh karangan** untuk 10 dosen,
   bukan data sebenarnya. Ganti dengan preferensi nyata sebelum angka S1 dilaporkan.
6. Jumlah sesi 49, kurang dari patokan sekitar 60. Dosen pengampu mengizinkan pemakaian
   semua sesi yang tersedia di jadwal semester ganjil.
7. Slot ke-5 (17.00-19.30) adalah tambahan agar ada 5 slot per hari.

## Protokol eksperimen

- Skrining: populasi 50/100/200, pc 0,6/0,8/0,9, pm 0,01/0,05/0,1, seleksi roulette dan
  turnamen (54 konfigurasi), 5 run per konfigurasi, seed 201-205, 150 generasi, dilakukan
  untuk AG berbobot polos dan AG UAS lengkap.
- Final: 3 konfigurasi teratas, 30 run (seed 1-30). Peringkat berdasarkan rata-rata penalti,
  seri dipecah dengan waktu komputasi.
- Ablasi: 4 varian operator pada konfigurasi terbaik dan pada konfigurasi awal, 30 run.
- Pembanding: AG UTS, AG UAS, Simulated Annealing, Hill Climbing, 30 run, anggaran evaluasi
  fitness sama (populasi x 151). SA: suhu 30 turun geometris ke 0,1.
- Uji statistik: Mann-Whitney U (Wilcoxon rank-sum) dua sisi pada penalti akhir.

## Ringkasan hasil

Konfigurasi terbaik hasil skrining: populasi 50, pc 0,6, pm 0,01, seleksi turnamen,
crossover uniform, elit 2, 150 generasi (anggaran 7.550 evaluasi).

| Metode (30 run) | Valid | Penalti rata-rata | Simpangan baku | Waktu rata-rata (detik) | Evaluasi hingga valid |
|---|---|---|---|---|---|
| AG versi UTS | 30/30 | 66,53 | 11,60 | 0,30 | 1.530 |
| AG UAS (terbaik) | 30/30 | 0,00 | 0,00 | 0,69 | 50 |
| Simulated Annealing | 30/30 | 0,13 | 0,35 | 0,38 | 590 |
| Hill Climbing | 30/30 | 0,00 | 0,00 | 0,38 | 607 |

Uji Mann-Whitney U terhadap AG UAS: AG UTS p < 0,001, Simulated Annealing p = 0,042,
Hill Climbing p = 1,0 (tidak berbeda). Dengan koreksi Bonferroni untuk tiga pembanding
(ambang 0,017), perbedaan terhadap Simulated Annealing tidak lagi nyata sehingga hanya
dianggap indikasi.

Ablasi operator (rata-rata penalti, 30 run):

| Varian | Konfigurasi terbaik (pm 0,01) | Konfigurasi awal (pm 0,05) |
|---|---|---|
| AG berbobot polos | 0,63 | 9,37 |
| + repair | 0,00 | 0,00 |
| + mutasi adaptif | 4,53 | 0,57 |
| + repair + mutasi adaptif | 0,00 | 0,00 |

## Catatan kejujuran untuk laporan

- Pada data ini masalahnya mudah. Dengan repair, AG sudah menemukan jadwal tanpa pelanggaran
  sejak generasi 1, dan seluruh 54 konfigurasi AG UAS mencapai penalti 0, sehingga skrining
  parameter pada AG lengkap tidak membedakan konfigurasi. Pengaruh parameter terlihat pada AG
  polos (misalnya pm 0,1 jelas merugikan).
- Hill Climbing mencapai hasil yang sama dengan AG UAS. Keunggulan AG UAS terlihat pada
  kecepatan di anggaran kecil (1.000 evaluasi: penalti 2,4 untuk AG, 12,0 untuk HC, 40,0 untuk
  SA), tetapi pada 2.500 evaluasi Hill Climbing sedikit lebih baik (0,17 berbanding 0,23).
- Sebagian besar keunggulan AG UAS atas AG UTS datang dari repair, yang bekerja seperti
  heuristik konstruktif. Mutasi adaptif membantu pada pm 0,05 tetapi merugikan pada pm 0,01,
  sehingga manfaatnya bergantung pada pm dasar.
- Seed 101-108 dipakai untuk memilih varian mutasi adaptif, seed 201-205 untuk skrining, dan
  seed 1-30 untuk hasil akhir, jadi ketiganya tidak tumpang tindih.
