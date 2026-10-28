"""
Aplikasi Streamlit: Penjadwalan Kuliah dengan Algoritma Genetika (UTS)

Cara menjalankan:
    pip install -r requirements.txt
    streamlit run app.py

Aplikasi memakai program di ga_penjadwalan.py (kode AG yang sama).
"""
import io
import os
import tempfile

import pandas as pd
import streamlit as st

import ga_penjadwalan as ga

st.set_page_config(page_title="Penjadwalan Kuliah dengan AG", layout="wide")

st.title("Penjadwalan Kuliah dengan Algoritma Genetika")
st.caption("Kelompok 10 - data Semester V dan VII, Jadwal Khusus TI UPR Ganjil 2026/2027")

# ---------------------------------------------------------------------------
# SIDEBAR: data dan parameter
# ---------------------------------------------------------------------------
st.sidebar.header("1. Data")
st.sidebar.write("Kosongkan untuk memakai data bawaan di folder `data/`.")
file_mk = st.sidebar.file_uploader("Mata kuliah (CSV)", type="csv", key="mk")
file_ruang = st.sidebar.file_uploader("Ruang (CSV)", type="csv", key="ruang")

st.sidebar.header("2. Parameter AG")
ukuran_pop = st.sidebar.select_slider("Ukuran populasi", options=[10, 20, 50, 100, 200], value=100)
generasi = st.sidebar.slider("Maksimum generasi", 50, 1000, 500, step=50)
pc = st.sidebar.slider("Probabilitas crossover (pc)", 0.0, 1.0, 0.8, step=0.05)
pm = st.sidebar.slider("Probabilitas mutasi (pm)", 0.0, 0.2, 0.05, step=0.01)
n_elit = st.sidebar.slider("Jumlah elit", 0, 5, 2)
seleksi = st.sidebar.selectbox("Metode seleksi", list(ga.SELEKSI.keys()), index=1)
crossover = st.sidebar.selectbox("Metode crossover", list(ga.CROSSOVER.keys()), index=1)

st.sidebar.header("3. Pengujian")
seed_awal = st.sidebar.number_input("Seed awal", min_value=0, value=1, step=1)
n_run = st.sidebar.number_input("Jumlah run (minimal 10 untuk pengujian UTS)", 1, 30, 1)
berhenti = st.sidebar.checkbox("Berhenti saat solusi valid ditemukan", value=True)

jalankan = st.sidebar.button("Jalankan AG", type="primary", width="stretch")


# ---------------------------------------------------------------------------
# MEMUAT DATA
# ---------------------------------------------------------------------------
def simpan_upload(berkas):
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
    tmp.write(berkas.getvalue())
    tmp.close()
    return tmp.name


def muat():
    p_mk = simpan_upload(file_mk) if file_mk else "data/mata_kuliah.csv"
    p_ruang = simpan_upload(file_ruang) if file_ruang else "data/ruang.csv"
    try:
        return ga.muat_data(p_mk, p_ruang)
    finally:
        for p, asli in ((p_mk, file_mk), (p_ruang, file_ruang)):
            if asli:
                os.unlink(p)


try:
    data = muat()
except Exception as e:  # format CSV salah, kolom hilang, dan sebagainya
    st.error(f"Data tidak bisa dibaca: {e}")
    st.info("Kolom yang dibutuhkan. Mata kuliah: id, mata_kuliah, kelompok, dosen, jumlah_mhs. "
            "Ruang: ruang, kapasitas.")
    st.stop()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Jumlah sesi", data.n_sesi)
c2.metric("Jumlah dosen", len(set(data.dosen)))
c3.metric("Jumlah ruang", data.n_ruang)
c4.metric("Slot waktu", ga.N_SLOT)

with st.expander("Lihat data yang dipakai"):
    kiri, kanan = st.columns([3, 1])
    kiri.dataframe(
        pd.DataFrame(
            {
                "mata_kuliah": data.nama,
                "kelompok": ["+".join(sorted(k)) for k in data.kelompok],
                "dosen": data.dosen,
                "jumlah_mhs": data.mhs,
            }
        ),
        width="stretch",
        hide_index=True,
    )
    kanan.dataframe(
        pd.DataFrame({"ruang": data.ruang, "kapasitas": data.kapasitas}),
        width="stretch",
        hide_index=True,
    )

# ---------------------------------------------------------------------------
# MENJALANKAN AG
# ---------------------------------------------------------------------------
if jalankan:
    param = dict(
        ukuran_pop=ukuran_pop, generasi=generasi, pc=pc, pm=pm, n_elit=n_elit,
        seleksi=seleksi, crossover=crossover, berhenti_saat_valid=berhenti,
    )
    hasil_run = []
    bar = st.progress(0.0, text="Menjalankan AG...")
    for k in range(int(n_run)):
        hasil_run.append(ga.jalankan_ga(data, seed=int(seed_awal) + k, **param))
        bar.progress((k + 1) / int(n_run), text=f"Run {k + 1} dari {int(n_run)} selesai")
    bar.empty()
    st.session_state["hasil"] = hasil_run
    st.session_state["data_terpakai"] = data

if "hasil" not in st.session_state:
    st.info("Atur parameter di sidebar, lalu klik **Jalankan AG**.")
    st.stop()

# ---------------------------------------------------------------------------
# MENAMPILKAN HASIL
# ---------------------------------------------------------------------------
hasil_run = st.session_state["hasil"]
data = st.session_state["data_terpakai"]
terbaik = max(hasil_run, key=lambda h: (h["fitness_terbaik"], -h["generasi_berjalan"]))

st.header("Hasil")
m1, m2, m3, m4 = st.columns(4)
m1.metric("Fitness terbaik", f"{terbaik['fitness_terbaik']:.4f}")
m2.metric("Pelanggaran kendala keras", terbaik["pelanggaran"])
gv = terbaik["generasi_valid"]
m3.metric("Generasi valid pertama", gv if gv is not None else "belum ditemukan")
m4.metric("Waktu komputasi", f"{terbaik['waktu_detik']:.2f} detik")

if terbaik["pelanggaran"] == 0:
    st.success("Jadwal valid: tidak ada bentrok dosen, ruang, atau kelompok, dan kapasitas ruang mencukupi.")
else:
    st.warning("Jadwal belum valid. Coba naikkan generasi, ukuran populasi, atau probabilitas mutasi.")

if len(hasil_run) > 1:
    st.subheader(f"Rekap {len(hasil_run)} run")
    rekap = ga.rekap_run(hasil_run)
    st.dataframe(rekap, width="stretch", hide_index=True)
    valid = rekap["generasi_valid_pertama"].dropna()
    st.write(
        f"Run valid: **{len(valid)} dari {len(rekap)}**"
        + (f" | rata-rata generasi valid pertama: **{valid.mean():.1f}**" if len(valid) else "")
    )

st.subheader(f"Grafik konvergensi (run terbaik, seed {terbaik['seed']})")
grafik = pd.DataFrame(
    {
        "Fitness terbaik": terbaik["riwayat_terbaik"],
        "Fitness rata-rata populasi": terbaik["riwayat_rata"],
    }
)
grafik.index.name = "Generasi"
st.line_chart(grafik)

st.subheader("Jadwal terbaik")
df = ga.dekode_jadwal(terbaik["individu"], data)
tabs = st.tabs(ga.HARI)
for tab, hari in zip(tabs, ga.HARI):
    with tab:
        bagian = df[df["hari"] == hari].drop(columns="hari")
        if bagian.empty:
            st.write("Tidak ada sesi pada hari ini.")
        else:
            st.dataframe(bagian, width="stretch", hide_index=True)

st.subheader("Unduh jadwal")
grid = ga.tabel_hari_x_slot(df)
buf = io.BytesIO()
ga.simpan_excel(df, grid, buf)
d1, d2 = st.columns(2)
d1.download_button(
    "Unduh CSV", df.to_csv(index=False).encode("utf-8"),
    file_name="jadwal_terbaik.csv", mime="text/csv", width="stretch",
)
d2.download_button(
    "Unduh Excel", buf.getvalue(), file_name="jadwal_terbaik.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    width="stretch",
)
