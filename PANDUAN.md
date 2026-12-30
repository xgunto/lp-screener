# Panduan Screener Strat A Meteora + Notifikasi Telegram (Gratis, Jalan Sendiri)

Panduan ini buat kamu yang belum pernah pakai GitHub. Ikuti urut dari atas ke bawah, pelan-pelan. Totalnya kira-kira 20–30 menit.

**Yang akan terjadi setelah selesai:** setiap jam, GitHub menjalankan screener Strat A. Kalau ada token yang lolos, kamu dapat pesan di Telegram dengan format:

```
Strat : A (0xandoriginal), Token : [nama], Modal : [x SOL] , Range : [-62%] , Keterangan : [saran]
https://app.meteora.ag/dlmm/[alamat pool]
```

Kalau tidak ada yang lolos, tidak ada pesan. Token yang sudah pernah dikirim tidak dikirim lagi.

**Yang perlu disiapkan:** HP dengan Telegram, dan laptop/PC untuk buka browser.

---

## Bagian 1 — Bikin bot Telegram lewat BotFather

1. Buka aplikasi **Telegram** di HP.
2. Di kolom pencarian, ketik **BotFather**. Pilih yang ada **centang biru** (akun resmi), namanya `@BotFather`.
3. Tekan **Start** (atau ketik `/start`).
4. Ketik `/newbot` lalu kirim.
5. BotFather minta **nama** bot. Ketik bebas, contoh: `Screener Strat A`. Kirim.
6. BotFather minta **username** bot. Harus diakhiri kata `bot`, contoh: `stratA_gunto_bot`. Kalau sudah dipakai orang lain, coba nama lain.
7. BotFather membalas dengan kalimat seperti *"Use this token to access the HTTP API"*, lalu ada kode panjang seperti:
   `123456789:AAHxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx`
   Ini **token bot**. Salin dan simpan di tempat aman (misalnya catatan di HP).
8. **Jangan kasih token ini ke orang lain** dan jangan tulis di file yang di-upload. Siapa pun yang punya token bisa mengendalikan bot kamu.

## Bagian 2 — Cari chat id kamu

1. Masih di Telegram, cari username bot yang barusan kamu buat (contoh `@stratA_gunto_bot`), buka, lalu tekan **Start**.
2. Ketik pesan apa saja ke bot itu, misalnya `halo`, lalu kirim. (Langkah ini wajib, supaya bot tahu kamu.)
3. Buka **browser** (Chrome di laptop atau HP), lalu ketik alamat ini di address bar:
   ```
   https://api.telegram.org/bot<TOKEN>/getUpdates
   ```
   Ganti `<TOKEN>` dengan token dari BotFather. Tulisan `bot` di depan token **tetap ada** dan tanda `<` `>` **dihapus**.
   Contoh bentuknya: `https://api.telegram.org/bot123456789:AAHxxxxxxxx/getUpdates`
4. Akan muncul teks. Cari bagian seperti ini:
   ```
   "chat":{"id":987654321,"first_name":"Gunto",...
   ```
   Angka setelah `"id":` itu **chat id** kamu (contoh `987654321`). Catat angkanya saja.
5. Kalau yang muncul `"result":[]` (kosong), berarti kamu belum kirim pesan ke bot. Ulangi langkah 1–2, lalu refresh halaman.
6. Chat id juga rahasia secukupnya, simpan bareng token.

## Bagian 3 — Bikin akun GitHub dan repo publik

1. Buka [https://github.com/signup](https://github.com/signup) di browser.
2. Isi email, password, dan username. Ikuti langkah verifikasi (biasanya ada kode yang dikirim ke email, atau puzzle).
3. Kalau ditanya paket, pilih yang **Free**.
4. Setelah masuk, klik tanda **+** di pojok kanan atas, lalu pilih **New repository**.
5. Isi:
   - **Repository name**: misalnya `meteora-strat-a`
   - **Visibility**: pilih **Public**
   - Centang **Add a README file** (boleh, nanti ketimpa atau tetap ada, tidak masalah)
6. Klik **Create repository**.

**Kenapa harus Public?** Di repo publik, GitHub Actions (mesin yang menjalankan screener tiap jam) **gratis tanpa batas menit**. Di repo privat ada batas menit gratis per bulan, dan kalau habis screener bisa berhenti. Yang terlihat publik hanya kode dan daftar pool yang sudah dikirim. **Token bot dan chat id tidak ikut terlihat**, karena disimpan sebagai *secret* (Bagian 5).

## Bagian 4 — Upload file

Ekstrak dulu file zip `meteora-strat-a.zip` di laptop. Isinya:

| File | Gunanya |
|---|---|
| `screener_strat_a.py` | Program screener |
| `config.json` | Angka-angka filter Strat A, modal, dan range |
| `requirements.txt` | Daftar kebutuhan Python (kosong, tidak perlu paket tambahan) |
| `README.md` | Penjelasan singkat |
| `PANDUAN.md` | Panduan ini |
| `state/sent.json` | Catatan token yang sudah dikirim (anti-spam) |
| `.github/workflows/screener.yml` | Jadwal jalan tiap jam di GitHub |
| `jalankan_laptop.bat`, `jalankan_tiap_jam_loop.bat` | Cadangan untuk jalan di laptop Windows |

### 4a. Upload file biasa

1. Buka halaman repo kamu di GitHub.
2. Klik **Add file** → **Upload files**.
3. Tarik (drag) file-file ini ke kotak upload: `screener_strat_a.py`, `config.json`, `requirements.txt`, `README.md`, `PANDUAN.md`, `jalankan_laptop.bat`, `jalankan_tiap_jam_loop.bat`.
   Kalau `README.md` ditolak karena sudah ada, tidak apa-apa, lewati saja.
4. Di bawah, klik tombol hijau **Commit changes**.

### 4b. Upload folder `state`

1. Klik **Add file** → **Upload files**.
2. Buka folder `state` hasil ekstrak, lalu tarik file `sent.json` ke kotak upload. **Sebelum dilepas**, GitHub biasanya membuat foldernya. Kalau setelah upload file itu muncul di halaman utama tanpa folder `state/`, pakai cara 4c dengan nama file `state/sent.json`, lalu isi dengan:
   ```
   {
     "sent": {}
   }
   ```
3. Klik **Commit changes**.

### 4c. Buat folder `.github/workflows` (penting!)

Folder yang namanya diawali titik (`.github`) sering **tidak ikut ter-upload** kalau di-drag. Jadi kita buat manual:

1. Di halaman repo, klik **Add file** → **Create new file**.
2. Di kotak nama file (yang bertuliskan *Name your file...*), ketik persis:
   ```
   .github/workflows/screener.yml
   ```
   Setiap kali kamu ketik tanda `/`, GitHub otomatis membuat foldernya.
3. Buka file `screener.yml` dari folder `.github/workflows` hasil ekstrak pakai Notepad (klik kanan → Open with → Notepad).
4. Tekan **Ctrl+A** (pilih semua), lalu **Ctrl+C** (salin).
5. Klik di kotak isi file di GitHub, tekan **Ctrl+V** (tempel).
6. Klik **Commit changes...** di kanan atas, lalu klik **Commit changes** lagi.

Cek: di halaman utama repo harus ada folder `.github`, folder `state`, dan file-file lainnya.

## Bagian 5 — Isi secrets (token dan chat id)

1. Di halaman repo, klik tab **Settings** (paling kanan).
2. Di menu kiri, klik **Secrets and variables** → **Actions**.
3. Klik **New repository secret**.
   - **Name**: `TELEGRAM_BOT_TOKEN` (huruf besar semua, persis)
   - **Secret**: tempel token bot dari BotFather
   - Klik **Add secret**.
4. Klik **New repository secret** lagi.
   - **Name**: `TELEGRAM_CHAT_ID`
   - **Secret**: isi chat id kamu
   - Klik **Add secret**.

Sekarang harus ada 2 secret. Nilainya tidak bisa dilihat lagi setelah disimpan, itu normal.

## Bagian 6 — Nyalakan Actions dan izinkan menulis

1. Klik tab **Actions** di atas. Kalau ada tombol hijau seperti **"I understand my workflows, go ahead and enable them"**, klik tombol itu.
2. Buka **Settings** → di menu kiri klik **Actions** → **General**.
3. Gulir ke bawah sampai bagian **Workflow permissions**.
4. Pilih **Read and write permissions**.
5. Klik **Save**.

Ini perlu supaya GitHub boleh menyimpan catatan anti-spam (`state/sent.json`) ke repo.

## Bagian 7 — Tes kirim pesan

1. Klik tab **Actions**.
2. Di kiri, klik **Screener Strat A Meteora**.
3. Di kanan, klik tombol **Run workflow**.
4. Di pilihan **mode**, pilih **test_message**.
5. Klik tombol hijau **Run workflow**.
6. Tunggu sekitar 10–30 detik, lalu refresh halaman. Akan muncul satu baris proses. Klik baris itu, lalu klik **screener**.
7. Cek Telegram: harus ada pesan *"Tes notifikasi Screener Strat A berhasil ..."*.

Kalau berhasil, lanjut tes scan: ulangi langkah 2–5 tapi pilih mode **dry_run**. Mode ini menjalankan scan sungguhan, tapi pesan hanya ditulis di log dan tidak dikirim ke Telegram. Lihat hasilnya di log (Bagian 8).

Setelah itu biarkan saja. Jadwal otomatis tiap jam akan jalan sendiri. GitHub kadang telat beberapa menit dari jadwal, itu normal.

## Bagian 8 — Cek log

1. Tab **Actions** → klik salah satu proses di daftar.
2. Klik **screener**.
3. Klik langkah **Jalankan screener** untuk melihat hasilnya. Yang perlu dilihat:
   - `LOLOS Strat A: ...` → jumlah token yang lolos.
   - `Tidak ada token yang lolos Strat A saat ini.` → tidak ada pesan dikirim.
   - `Terkirim ke Telegram: ...` → pesan berhasil dikirim.
   - `GAGAL kirim ke Telegram` → biasanya secret salah nama atau salah isi. Ulangi Bagian 5.
4. Langkah **Simpan status anti-spam ke repo** menunjukkan apakah catatan anti-spam disimpan.

Tanda centang hijau = berhasil. Tanda silang merah = gagal; buka langkah yang merah untuk melihat pesannya.

## Bagian 9 — Kalau jadwal berhenti setelah 60 hari

GitHub **menjeda jadwal otomatis** kalau repo tidak ada aktivitas selama **60 hari**. Biasanya ini tidak terjadi, karena setiap kali ada token baru yang dikirim, GitHub menyimpan `state/sent.json` dan itu dihitung sebagai aktivitas. Tapi kalau lama sekali tidak ada token yang lolos, jadwal bisa dijeda.

Kalau itu terjadi:
1. GitHub biasanya kirim email peringatan.
2. Buka tab **Actions**. Akan ada pemberitahuan bahwa workflow dijadwalkan dijeda, dengan tombol **Enable workflow**. Klik tombol itu.
3. Atau: klik **Screener Strat A Meteora** di kiri, lalu klik menu **...** di kanan, pilih **Enable workflow**.
4. Jalankan sekali manual (mode **scan**) untuk memastikan jalan lagi.

## Bagian 10 — Cadangan: jalankan di laptop Windows

Kalau GitHub bermasalah, screener bisa jalan di laptop. Laptop harus **menyala dan tersambung internet** saat jam jalan.

### 10a. Install Python
1. Buka [https://www.python.org/downloads/](https://www.python.org/downloads/) dan klik **Download Python**.
2. Jalankan file installer. **Centang "Add python.exe to PATH"** di bagian bawah jendela pertama. Ini penting.
3. Klik **Install Now**, tunggu sampai selesai.

### 10b. Siapkan folder
1. Ekstrak `meteora-strat-a.zip`, misalnya ke `C:\meteora-strat-a`.
2. Buka folder itu. Klik address bar di File Explorer, ketik `cmd`, tekan Enter. Jendela hitam (Command Prompt) terbuka di folder itu.
3. Ketik:
   ```
   pip install -r requirements.txt
   ```
   lalu Enter. (Tidak ada yang di-install, ini hanya memastikan perintahnya jalan.)

### 10c. Isi token dan chat id di laptop
Di jendela Command Prompt yang sama, ketik dua baris ini (ganti dengan punyamu), masing-masing lalu Enter:
```
setx TELEGRAM_BOT_TOKEN "token_bot_kamu"
setx TELEGRAM_CHAT_ID "chat_id_kamu"
```
Tutup jendela Command Prompt, lalu buka lagi dengan cara yang sama (supaya isian baru terbaca).

Tes kirim pesan:
```
set TEST_MESSAGE=1
python screener_strat_a.py
```
Cek Telegram. Setelah itu tutup jendela supaya mode tes tidak terbawa.

Tes scan tanpa kirim:
```
set DRY_RUN=1
python screener_strat_a.py
```

### 10d. Jalan otomatis tiap jam dengan Task Scheduler
1. Klik tombol Start Windows, ketik **Task Scheduler**, buka.
2. Di kanan, klik **Create Basic Task...**
3. Name: `Screener Strat A`. Klik **Next**.
4. Pilih **Daily**. Klik **Next**. Pilih jam mulai, klik **Next**.
5. Pilih **Start a program**. Klik **Next**.
6. **Program/script**: klik **Browse...**, pilih file `jalankan_laptop.bat` di folder screener.
7. **Start in (optional)**: isi folder screener, contoh `C:\meteora-strat-a`.
8. Klik **Next**, centang **Open the Properties dialog...**, klik **Finish**.
9. Di tab **Triggers**, pilih trigger yang ada, klik **Edit...**. Centang **Repeat task every:** dan pilih **1 hour**, untuk **for a duration of:** pilih **Indefinitely**. Klik **OK**.
10. Klik **OK**.

Catatan: `setx` hanya terbaca oleh program yang dibuka setelahnya. Kalau Task Scheduler sudah terbuka sebelum `setx`, restart laptop sekali.

### 10e. Cara paling sederhana: loop
Klik dua kali `jalankan_tiap_jam_loop.bat`. Jendela hitam akan menjalankan screener, menunggu 1 jam, lalu ulang terus. Biarkan jendela itu terbuka. Tutup jendela untuk berhenti.

**Penting:** jangan jalankan versi laptop bersamaan dengan GitHub Actions. Keduanya punya catatan anti-spam sendiri-sendiri, jadi kamu bisa dapat pesan dobel. Kalau pakai laptop, matikan dulu jadwal di GitHub (Actions → Screener Strat A Meteora → menu **...** → **Disable workflow**).

---

## Mengubah angka

Buka `config.json` (di GitHub: klik file → ikon pensil).
- `notifikasi.modal_sol`: angka modal yang ditulis di pesan. Nilai awal **1**.
- `notifikasi.range`: range yang ditulis di pesan. Nilai awal **"-62%"**.
- `strat_a.require_steps`: `"both"` = harus lolos Step 1 dan Step 2 (bawaan).
- Filter lain ada di bagian `strat_a`, `evilpanda_partial`, dan `trend_filter`.

Setelah edit di GitHub, klik **Commit changes**.

Hasil screener bukan saran keuangan. Selalu cek chart dan kondisi token sebelum masuk posisi.

---

## Versi perbaikan: kalau sudah memasang paket sebelumnya

Jika paket sebelumnya sudah terpasang di GitHub, ganti tiga file dengan isi dari paket baru ini:
- `screener_strat_a.py`
- `config.json`
- `README.md`

Jangan timpa `state/sent.json` supaya catatan notifikasi lama tetap ada. Kalau kamu sudah mengubah modal atau range di `config.json`, salin perubahan itu ke file baru. Jika sebelumnya mengedit ketiga file melalui GitHub, cara paling sederhana adalah menyalin seluruh isi file baru ke editor masing-masing file di GitHub.

Versi ini juga memeriksa filter tambahan EvilPanda dan menolak token yang Supertrend 15 menitnya merah. Keduanya bisa dimatikan dengan mengubah `enabled` menjadi `false` pada `evilpanda_partial` atau `trend_filter` di `config.json`.
Bot standalone ini hanya mengirim kandidat baru. Bot tidak memantau posisi yang sudah dibuka, jadi pasang TP/SL sebelum membuka posisi.
