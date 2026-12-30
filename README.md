# Screener Meteora Strat A (gaya 0xandoriginal) — mandiri + Telegram

Versi mandiri dari screener Strat A. Jalan tiap jam di GitHub Actions (gratis di repo publik) dan kirim notifikasi Telegram hanya kalau ada token baru yang lolos. Tidak butuh API key berbayar, tidak memakai dompet, tidak trading.

**Panduan pemasangan langkah demi langkah: [PANDUAN.md](PANDUAN.md)**

## Aturan Strat A (dari `config.json`)

Step 1 — Meteora Top Performers, jendela 2 jam:
- Umur pool ≥ 4 jam
- MCap ≥ $250.000
- Holders ≥ 500
- Volume (2 jam) ≥ $2.000
- Active TVL ≥ $5.000
- Fee/Active TVL (2 jam) ≥ 0,3%

Step 2 — jendela 1 jam, dihitung dari data Meteora:
- MCap ≥ $250.000
- Liquidity (TVL) ≥ $5.000
- Volume 24 jam ≥ $1.000
- Fee/TVL 1 jam ≥ 1%
- Perubahan Fee/TVL 1 jam ≥ +1% (dibanding 1 jam sebelumnya)

Safety — RugCheck harus "good": tidak rugged, tidak ada risiko level danger, mint authority dan freeze authority sudah dicabut.

Token harus lolos **Step 1 dan Step 2 dan RugCheck good** (`require_steps: "both"`), lalu melewati dua pemeriksaan tambahan:
- Pemeriksaan tambahan EvilPanda (sebagian): volume 24 jam DexScreener minimal $1.000.000, token punya gambar, dan 10 holder terbesar (di luar pool/locker) memegang kurang dari 30%.
- Supertrend(10,3) pada candle 15 menit terakhir yang sudah ditutup harus hijau. Jika datanya tidak tersedia, token tidak dikirim.

## Pesan Telegram

```
Strat : A (0xandoriginal), Token : [nama], Modal : [x SOL] , Range : [-62%] , Keterangan : [saran]
https://app.meteora.ag/dlmm/[alamat pool]
```

Token dan chat id dibaca dari environment variable `TELEGRAM_BOT_TOKEN` dan `TELEGRAM_CHAT_ID`.

## Menjalankan manual

```
pip install -r requirements.txt
python screener_strat_a.py              # scan + kirim
DRY_RUN=1 python screener_strat_a.py    # scan, pesan hanya dicetak (Windows: set DRY_RUN=1)
TEST_MESSAGE=1 python screener_strat_a.py   # kirim satu pesan tes
```

## Anti-spam

Pool/token yang sudah dikirim dicatat di `state/sent.json`. GitHub Actions menyimpan file ini kembali ke repo. Catatan lebih tua dari 7 hari dihapus.

Sumber data publik: Meteora Pool Discovery API (`pool-discovery-api.datapi.meteora.ag`), Meteora DLMM API, RugCheck (`api.rugcheck.xyz`), DexScreener, dan GeckoTerminal.
