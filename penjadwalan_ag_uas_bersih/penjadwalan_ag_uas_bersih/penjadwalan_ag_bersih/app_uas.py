"""
Aplikasi Streamlit tahap UAS: Penjadwalan Kuliah dengan Algoritma Genetika

Cara menjalankan:
    pip install -r requirements.txt
    streamlit run app_uas.py

Fitur: unggah data (mata kuliah, ruang, preferensi dosen), atur parameter dan bobot,
pilih algoritma (AG UAS, AG versi UTS, Simulated Annealing, Hill Climbing), jalankan
beberapa run, lihat grafik konvergensi, dan unduh jadwal (CSV dan Excel).
Aplikasi hanya memanggil fungsi di ga_uas.py dan ga_penjadwalan.py.
"""
import io
import os
import tempfile

import pandas as pd
import streamlit as st

import ga_penjadwalan as ga
import ga_uas as u

st.set_page_config(page_title="Penjadwalan Kuliah dengan AG (UAS)", layout="wide")

st.title("Penjadwalan Kuliah dengan Algoritma Genetika (UAS)")
st.caption("Kelompok 10 - semua sesi Jadwal Khusus TI UPR Ganjil 2026/2027")

# ---------------------------------------------------------------------------
# SIDEBAR
# ---------------------------------------------------------------------------
st.sidebar.header("1. Data")
st.sidebar.write("Kosongkan untuk memakai data bawaan di folder `data_uas/`.")
file_mk = st.sidebar.file_uploader("Mata kuliah (CSV)", type="csv", key="mk")
file_ruang = st.sidebar.file_uploader("Ruang (CSV)", type="csv", key="ruang")
file_pref = st.sidebar.file_uploader("Preferensi dosen (CSV, opsional)", type="csv", key="pref")

st.sidebar.header("2. Algoritma")
algoritma = st.sidebar.selectbox(
    "Algoritma", ["AG UAS (perbaikan)", "AG versi UTS", "Simulated Annealing", "Hill Climbing"]
)

st.sidebar.header("3. Parameter")
ukuran_pop = st.sidebar.select_slider("Ukuran populasi", options=[20, 50, 100, 200], value=100)
generasi = st.sidebar.slider("Jumlah generasi", 50, 500, 150, step=10)
pc = st.sidebar.slider("Probabilitas crossover (pc)", 0.0, 1.0, 0.8, step=0.05)
pm = st.sidebar.slider("Probabilitas mutasi (pm)", 0.0, 0.2, 0.05, step=0.01)
n_elit = st.sidebar.slider("Jumlah elit", 0, 5, 2)
daftar_seleksi = list(ga.SELEKSI.keys())
seleksi = st.sidebar.selectbox("Metode seleksi", daftar_seleksi, index=daftar_seleksi.index("turnamen"))
daftar_cx = list(ga.CROSSOVER.keys())
crossover = st.sidebar.selectbox("Metode crossover", daftar_cx, index=daftar_cx.index("uniform"))
repair = st.sidebar.checkbox("Repair operator", value=True)
adaptif = st.sidebar.checkbox("Mutasi adaptif", value=True)

st.sidebar.header("4. Bobot fitness")
w_keras = st.sidebar.number_input("Bobot kendala keras", 1, 1000, u.BOBOT_KERAS)
w1 = st.sidebar.number_input("Bobot S1 (preferensi dosen)", 0, 50, u.BOBOT_S1)
w2 = st.sidebar.number_input("Bobot S2 (jeda panjang)", 0, 50, u.BOBOT_S2)
w3 = st.sidebar.number_input("Bobot S3 (sesi sore)", 0, 50, u.BOBOT_S3)

st.sidebar.header("5. Pengujian")
n_run = st.sidebar.number_input("Jumlah run", 1, 30, 1)
seed_awal = st.sidebar.number_input("Seed awal", min_value=0, value=1, step=1)
jalankan = st.sidebar.button("Jalankan", type="primary", width="stretch")


# ---------------------------------------------------------------------------
# MEMUAT DATA
# ---------------------------------------------------------------------------
def simpan_upload(berkas):
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
    tmp.write(berkas.getvalue())
    tmp.close()
    return tmp.name


def muat():
    p_mk = simpan_upload(file_mk) if file_mk else "data_uas/mata_kuliah.csv"
    p_ruang = simpan_upload(file_ruang) if file_ruang else "data_uas/ruang.csv"
    p_pref = simpan_upload(file_pref) if file_pref else "data_uas/preferensi_dosen.csv"
    try:
        data = ga.muat_data(p_mk, p_ruang)
        pref = u.muat_preferensi(p_pref) if os.path.exists(p_pref) else {}
        return data, pref
    finally:
        for p, asli in ((p_mk, file_mk), (p_ruang, file_ruang), (p_pref, file_pref)):
            if asli:
                os.unlink(p)


try:
    data, pref = muat()
except Exception as e:  # format CSV salah, kolom hilang, nama hari salah, dan sebagainya
    st.error(f"Data tidak bisa dibaca: {e}")
    st.info("Kolom yang dibutuhkan. Mata kuliah: id, mata_kuliah, kelompok, dosen, jumlah_mhs. "
            "Ruang: ruang, kapasitas. Preferensi: dosen, hari_dihindari, slot_dihindari.")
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
    st.write(f"Dosen dengan preferensi waktu: **{len(pref)}**")

# ---------------------------------------------------------------------------
# MENJALANKAN
# ---------------------------------------------------------------------------
if jalankan:
    penilai = u.Penilai(data, pref, w_keras=w_keras, w1=w1, w2=w2, w3=w3)
    kw_ag = dict(ukuran_pop=ukuran_pop, generasi=generasi, pc=pc, pm=pm, n_elit=n_elit,
                 seleksi=seleksi, crossover=crossover)
    anggaran = ukuran_pop * (generasi + 1)
    hasil_run = []
    bar = st.progress(0.0, text="Menjalankan...")
    for k in range(int(n_run)):
        s = int(seed_awal) + k
        if algoritma == "AG UAS (perbaikan)":
            h = u.jalankan_ga_uas(penilai, s, repair=repair, mutasi_adaptif=adaptif, **kw_ag)
        elif algoritma == "AG versi UTS":
            h = u.jalankan_ga_uts(penilai, s, **kw_ag)
        elif algoritma == "Simulated Annealing":
            h = u.jalankan_sa(penilai, s, n_eval=anggaran)
        else:
            h = u.jalankan_hc(penilai, s, n_eval=anggaran)
        hasil_run.append(h)
        bar.progress((k + 1) / int(n_run), text=f"Run {k + 1} dari {int(n_run)} selesai")
    bar.empty()
    st.session_state["hasil"] = hasil_run
    st.session_state["data_terpakai"] = data
    st.session_state["algoritma"] = algoritma
    st.session_state["anggaran"] = anggaran
    st.session_state["langkah"] = ukuran_pop if algoritma.startswith("AG") else 100

if "hasil" not in st.session_state:
    st.info("Atur data, algoritma, dan parameter di sidebar, lalu klik **Jalankan**.")
    st.stop()

# ---------------------------------------------------------------------------
# HASIL
# ---------------------------------------------------------------------------
hasil_run = st.session_state["hasil"]
data = st.session_state["data_terpakai"]
terbaik = min(hasil_run, key=lambda h: (h["penalti"], h["waktu_detik"]))

st.header(f"Hasil: {st.session_state['algoritma']}")
m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Penalti terbobot", f"{terbaik['penalti']:.0f}")
m2.metric("Pelanggaran keras", terbaik["keras"])
m3.metric("Pelanggaran lunak (S1/S2/S3)", f"{terbaik['s1']}/{terbaik['s2']}/{terbaik['s3']}")
gv = terbaik["generasi_valid"]
m4.metric("Valid pertama (generasi/langkah)", gv if gv is not None else "belum ditemukan")
m5.metric("Waktu komputasi", f"{terbaik['waktu_detik']:.2f} detik")

if terbaik["keras"] == 0 and terbaik["lunak"] == 0:
    st.success("Jadwal valid dan seluruh kendala lunak terpenuhi.")
elif terbaik["keras"] == 0:
    st.info("Jadwal valid (tanpa bentrok). Masih ada pelanggaran kendala lunak.")
else:
    st.warning("Jadwal belum valid. Coba naikkan generasi atau ukuran populasi, atau aktifkan repair.")

if len(hasil_run) > 1:
    st.subheader(f"Rekap {len(hasil_run)} run")
    rekap = pd.DataFrame(
        [
            {
                "run": k + 1, "seed": h["seed"], "valid": h["valid"], "keras": h["keras"],
                "S1": h["s1"], "S2": h["s2"], "S3": h["s3"], "penalti": h["penalti"],
                "valid_pertama": h["generasi_valid"], "waktu_detik": round(h["waktu_detik"], 2),
            }
            for k, h in enumerate(hasil_run)
        ]
    )
    st.dataframe(rekap, width="stretch", hide_index=True)
    ringkas = u.ringkas_banyak(hasil_run)
    st.write(
        f"Run valid: **{ringkas['valid']}** | penalti rata-rata: **{ringkas['penalti_rata2']:.2f}** "
        f"(simpangan baku {ringkas['penalti_sd']:.2f}) | waktu rata-rata: "
        f"**{ringkas['waktu_rata2']:.2f} detik**"
    )

if st.session_state["algoritma"] != "AG versi UTS":
    st.subheader(f"Grafik konvergensi (run terbaik, seed {terbaik['seed']})")
    langkah = st.session_state["langkah"]
    grafik = pd.DataFrame({"Penalti terbaik": terbaik["riwayat_penalti"]})
    if st.session_state["algoritma"].startswith("AG"):
        grafik["Penalti rata-rata populasi"] = terbaik["riwayat_rata"]
    grafik.index = [k * langkah for k in range(len(grafik))]
    grafik.index.name = "Jumlah evaluasi fitness"
    st.line_chart(grafik)
    st.caption("Penalti = bobot keras x pelanggaran keras + bobot lunak x pelanggaran lunak. "
               "Semakin rendah semakin baik, 0 berarti tidak ada pelanggaran.")
else:
    st.info("AG versi UTS tidak melacak penalti terbobot per generasi, jadi grafik tidak ditampilkan.")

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
    file_name="jadwal_terbaik_uas.csv", mime="text/csv", width="stretch",
)
d2.download_button(
    "Unduh Excel", buf.getvalue(), file_name="jadwal_terbaik_uas.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    width="stretch",
)
