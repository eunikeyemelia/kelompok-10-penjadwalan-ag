@echo off
cd /d "%~dp0"
title Penjadwalan Kuliah AG - Kelompok 10
echo ==================================================
echo   Penjadwalan Kuliah dengan Algoritma Genetika
echo   Kelompok 10
echo ==================================================
echo.

if not exist app.py goto TIDAK_ADA_APP

set PY=python
where python >nul 2>nul
if not errorlevel 1 goto ADA_PYTHON
where py >nul 2>nul
if errorlevel 1 goto TIDAK_ADA_PYTHON
set PY=py

:ADA_PYTHON
echo [1/2] Memasang library yang dibutuhkan.
echo       Pertama kali butuh internet dan bisa memakan beberapa menit.
%PY% -m pip install --quiet pandas matplotlib openpyxl "streamlit>=1.50"
if errorlevel 1 goto GAGAL_PASANG

if exist "%USERPROFILE%\.streamlit\credentials.toml" goto JALANKAN
mkdir "%USERPROFILE%\.streamlit" 2>nul
> "%USERPROFILE%\.streamlit\credentials.toml" echo [general]
>> "%USERPROFILE%\.streamlit\credentials.toml" echo email = ""

:JALANKAN
echo.
echo [2/2] Menjalankan aplikasi. Browser akan terbuka otomatis.
echo       Jika tidak terbuka, buka Chrome lalu ketik: localhost:8501
echo       JANGAN menutup jendela ini selama aplikasi dipakai.
echo       Untuk berhenti, tekan Ctrl + C lalu tutup jendela ini.
echo.
%PY% -m streamlit run app.py
pause
exit /b 0

:TIDAK_ADA_APP
echo File app.py tidak ditemukan di folder ini.
echo Pastikan file JALANKAN_APLIKASI.bat berada satu folder dengan app.py.
pause
exit /b 1

:TIDAK_ADA_PYTHON
echo Python belum terpasang di komputer ini.
echo Unduh dari python.org lalu centang "Add Python to PATH" saat instalasi.
echo Setelah itu klik dua kali file ini lagi.
pause
exit /b 1

:GAGAL_PASANG
echo.
echo Gagal memasang library. Periksa koneksi internet lalu coba lagi.
pause
exit /b 1
