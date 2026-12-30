#!/usr/bin/env python3
"""Screener Meteora DLMM - Strat A (gaya 0xandoriginal), versi mandiri + notifikasi Telegram.

Hanya membaca data publik Meteora dan RugCheck (tanpa API key, tanpa dompet, tanpa trading).
Token & chat id Telegram dibaca dari environment variable TELEGRAM_BOT_TOKEN dan TELEGRAM_CHAT_ID.

Mode:
  python screener_strat_a.py                 -> scan, kirim Telegram kalau ada yang lolos & belum pernah dikirim
  DRY_RUN=1 python screener_strat_a.py       -> scan, pesan hanya dicetak (tidak dikirim, state tidak diubah)
  TEST_MESSAGE=1 python screener_strat_a.py  -> kirim satu pesan tes ke Telegram
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone, timedelta

DISCOVERY = "https://pool-discovery-api.datapi.meteora.ag"
RUGCHECK = "https://api.rugcheck.xyz"
TELEGRAM = "https://api.telegram.org"
HERE = os.path.dirname(os.path.abspath(__file__))
WIB = timezone(timedelta(hours=7))
VALID_TF = {"5m", "30m", "1h", "2h", "4h", "12h", "24h"}
STATE_PATH = os.path.join(HERE, "state", "sent.json")

NOTES, ERRORS = [], []


def env_flag(name):
    return os.environ.get(name, "").strip().lower() in ("1", "true", "yes", "ya", "on")


# ---------------------------------------------------------------- HTTP
class Http:
    def __init__(self, cfg):
        self.timeout = cfg.get("timeout_seconds", 30)
        self.retries = cfg.get("max_retries", 5)
        self.delay = cfg.get("delay_between_requests_seconds", 0.25)
        self.calls = 0
        self.last = 0.0

    def get_json(self, url, params=None, ok404=False):
        if params:
            url = url + "?" + urllib.parse.urlencode(params)
        backoff = 2.0
        for attempt in range(self.retries + 1):
            wait = self.delay - (time.time() - self.last)
            if wait > 0:
                time.sleep(wait)
            self.last = time.time()
            self.calls += 1
            try:
                req = urllib.request.Request(url, headers={
                    "User-Agent": "meteora-strat-a/1.0 (read-only)",
                    "Accept": "application/json"})
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    return json.loads(r.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                if e.code == 404 and ok404:
                    return None
                if e.code in (429, 500, 502, 503, 504) and attempt < self.retries:
                    ra = e.headers.get("Retry-After") if e.headers else None
                    try:
                        pause = float(ra) if ra else backoff
                    except ValueError:
                        pause = backoff
                    time.sleep(min(pause, 60))
                    backoff *= 2
                    continue
                body = ""
                try:
                    body = e.read().decode("utf-8", "replace")[:200]
                except Exception:
                    pass
                raise RuntimeError("HTTP %s untuk %s %s" % (e.code, url, body))
            except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError) as e:
                if attempt < self.retries:
                    time.sleep(backoff)
                    backoff *= 2
                    continue
                raise RuntimeError("Gagal mengambil %s: %s" % (url, e))
        raise RuntimeError("Gagal mengambil %s" % url)


def num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if f != f:
        return None
    return f


# ---------------------------------------------------------------- Meteora
def fetch_all_pools(http, filter_by, timeframe):
    out, after, seen = [], None, set()
    while True:
        params = {"page_size": 1000, "category": "all", "timeframe": timeframe, "filter_by": filter_by}
        if after:
            params["after_key"] = after
        d = http.get_json(DISCOVERY + "/pools", params)
        for p in d.get("data") or []:
            a = p.get("pool_address")
            if a and a not in seen:
                seen.add(a)
                out.append(p)
        if not d.get("has_more") or not d.get("after_key"):
            break
        after = d["after_key"]
    return out


def pick_token(pool, quotes):
    """Token yang dinilai = sisi yang bukan quote (SOL/USDC/USDT)."""
    x, y = pool.get("token_x") or {}, pool.get("token_y") or {}
    xq, yq = x.get("address") in quotes, y.get("address") in quotes
    if xq and yq:
        return None, None
    if xq and not yq:
        return y, "y"
    return x, "x"


def hours_since(ms, now_ms):
    ms = num(ms)
    if not ms or ms <= 0:
        return None
    return (now_ms - ms) / 3.6e6


def token_price_change_pct(pool, side):
    """Perubahan harga pool pada jendela waktu tsb, dilihat dari sisi token.
    pool_price = harga token_x dalam token_y. Kalau token yang dinilai ada di sisi y, dibalik."""
    c = num(pool.get("pool_price_change_pct"))
    if c is None:
        return None
    if side == "y":
        if c <= -100:
            return None
        return ((1.0 / (1.0 + c / 100.0)) - 1.0) * 100.0
    return c


def check_min(value, threshold, label, fails):
    if threshold is None:
        return
    if value is None:
        fails.append(label + " (data tidak ada)")
    elif value < threshold:
        fails.append("%s %s < %s" % (label, fmt_num(value), fmt_num(threshold)))


def fmt_num(v):
    if v is None:
        return "-"
    if abs(v) >= 1000:
        return "{:,.0f}".format(v)
    return ("%.2f" % v).rstrip("0").rstrip(".")


def evaluate_step1(r, c):
    f = []
    check_min(r["pool_age_h"], c.get("min_pool_age_hours"), "Umur pool (jam)", f)
    check_min(r["mcap"], c.get("min_market_cap_usd"), "MCap", f)
    check_min(r["holders"], c.get("min_holders"), "Holders", f)
    check_min(r["s1_volume"], c.get("min_volume_usd"), "Volume", f)
    check_min(r["active_tvl"], c.get("min_active_tvl_usd"), "Active TVL", f)
    check_min(r["fee_active_tvl_pct"], c.get("min_fee_active_tvl_pct"), "Fee/ActiveTVL %", f)
    return (not f), f


def evaluate_step2(r, c):
    f = []
    check_min(r["mcap"], c.get("step2_min_market_cap_usd"), "MCap", f)
    check_min(r["liquidity"], c.get("step2_min_liquidity_usd"), "Liquidity", f)
    check_min(r["volume_24h"], c.get("step2_min_volume_24h_usd"), "Vol 24h", f)
    check_min(r["fee_tvl_1h_pct"], c.get("min_fee_tvl_1h_pct"), "Fee/TVL 1h %", f)
    check_min(r["fee_tvl_chg_1h_pct"], c.get("min_fee_tvl_change_1h_pct"), "Perubahan Fee/TVL 1h %", f)
    return (not f), f


# ---------------------------------------------------------------- RugCheck
def rugcheck_eval(http, mint, c):
    try:
        d = http.get_json(RUGCHECK + "/v1/tokens/" + mint + "/report", ok404=True)
    except RuntimeError as e:
        return {"status": "error", "reasons": [str(e)[:200]]}
    if not d or not isinstance(d, dict) or d.get("error"):
        return {"status": "unavailable", "reasons": ["laporan RugCheck tidak ditemukan"]}
    risks = d.get("risks") or []
    danger = [r.get("name") for r in risks if str(r.get("level", "")).lower() == "danger"]
    warn = [r.get("name") for r in risks if str(r.get("level", "")).lower() == "warn"]
    mint_revoked = d.get("mintAuthority") in (None, "")
    freeze_revoked = d.get("freezeAuthority") in (None, "")
    reasons = []
    if c.get("require_not_rugged", True) and d.get("rugged"):
        reasons.append("ditandai rugged")
    if c.get("require_no_danger_risks", True) and danger:
        reasons.append("risiko danger: " + "; ".join(str(x) for x in danger))
    if c.get("require_mint_authority_revoked", True) and not mint_revoked:
        reasons.append("mint authority masih aktif")
    if c.get("require_freeze_authority_revoked", True) and not freeze_revoked:
        reasons.append("freeze authority masih aktif")
    mx = c.get("max_score_normalised")
    sn = num(d.get("score_normalised"))
    if mx is not None and (sn is None or sn > mx):
        reasons.append("score_normalised %s > %s" % (sn, mx))
    known = d.get("knownAccounts") or {}
    pool_types = {"AMM", "LOCKER", "CLOB"}
    th = d.get("topHolders") or []
    ex = [h for h in th if known.get(h.get("address"), {}).get("type") not in pool_types
          and known.get(h.get("owner"), {}).get("type") not in pool_types]
    top10 = sum(num(h.get("pct")) or 0 for h in ex[:10]) if th else None
    return {"status": "good" if not reasons else "bad", "reasons": reasons,
            "top10_holders_pct_excl_pools": None if top10 is None else round(top10, 2),
            "warn_risks": warn, "score_normalised": sn}


# ---------------------------------------------------------------- State anti-spam
def load_state(path=STATE_PATH):
    try:
        with open(path, encoding="utf-8") as f:
            st = json.load(f)
        if not isinstance(st, dict) or not isinstance(st.get("sent"), dict):
            raise ValueError("format state tidak dikenal")
        return st
    except FileNotFoundError:
        return {"sent": {}}
    except (ValueError, json.JSONDecodeError) as e:
        NOTES.append("File state rusak (%s); dianggap kosong." % e)
        return {"sent": {}}


def prune_state(st, days, now=None):
    """Buang catatan yang lebih tua dari 'days' hari. Mengembalikan True kalau ada yang dibuang."""
    now = now or datetime.now(timezone.utc)
    keep, removed = {}, 0
    for pool, info in st.get("sent", {}).items():
        ts = info.get("sent_at_utc") if isinstance(info, dict) else None
        try:
            t = datetime.fromisoformat(ts)
            if t.tzinfo is None:
                t = t.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            keep[pool] = info  # tanggal tidak terbaca: tetap disimpan supaya tidak spam
            continue
        if now - t > timedelta(days=days):
            removed += 1
        else:
            keep[pool] = info
    st["sent"] = keep
    return removed > 0


def save_state(st, path=STATE_PATH):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    st = dict(st)
    st["_catatan"] = "Daftar pool yang sudah dikirim ke Telegram (anti-spam). Diurus otomatis oleh skrip dan GitHub Actions, jangan diedit."
    st["sent"] = dict(sorted(st.get("sent", {}).items()))
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


# ---------------------------------------------------------------- Pesan
def fmt_pct(v, sign=False):
    if v is None:
        return "tidak ada data"
    return ("%+.2f%%" if sign else "%.2f%%") % v


def fmt_usd(v):
    if v is None:
        return "-"
    if abs(v) >= 1e6:
        return "$%.2fM" % (v / 1e6)
    if abs(v) >= 1e3:
        return "$%.1fK" % (v / 1e3)
    return "$%.0f" % v


def fmt_modal(v):
    try:
        f = float(v)
        return ("%g" % f)
    except (TypeError, ValueError):
        return str(v)


def build_keterangan(r, ncfg):
    rng = str(ncfg.get("range", "-62%"))
    parts = [
        "Fee/ActiveTVL 2h %s" % fmt_pct(r["fee_active_tvl_pct"]),
        "Fee/TVL 1h %s" % fmt_pct(r["fee_tvl_1h_pct"]),
        "perubahan Fee/TVL 1h %s" % fmt_pct(r["fee_tvl_chg_1h_pct"], True),
        "perubahan harga 1h %s" % fmt_pct(r["price_chg_1h_pct"], True),
        "MCap %s, holder %s" % (fmt_usd(r["mcap"]), "-" if r["holders"] is None else int(r["holders"])),
        "RugCheck aman (mint & freeze authority dicabut, tanpa risiko danger, tidak rugged)",
    ]
    tr = r.get("trend") or {}
    if tr.get("status") == "green":
        parts.append("Supertrend 15m hijau (level indikatif %.6g %s)" % (tr["value"], r.get("quote") or ""))
    saran = ("Saran: Bid Ask single side SOL, range %s dari harga sekarang. Close kalau harga sudah di atas batas atas "
             "range lebih dari 1 jam, atau kalau Fee/TVL 1h turun jauh di bawah 1%%. Cut loss kalau Supertrend 15m berubah merah dan transaksi jual 1 jam lebih banyak dari beli, atau kalau candle 15m "
             "ditutup di bawah batas bawah range. Pasang TP/SL sebelum masuk. Bot ini hanya mengirim kandidat baru, bukan peringatan untuk posisi terbuka. Cek chart dulu sebelum masuk." % rng)
    return "; ".join(parts) + ". " + saran


def build_message(r, ncfg):
    name = r.get("symbol") or r.get("name") or r.get("mint")
    line = ("Strat : A (0xandoriginal), Token : %s, Modal : %s SOL , Range : %s , Keterangan : %s"
            % (name, fmt_modal(ncfg.get("modal_sol", 1)), ncfg.get("range", "-62%"), build_keterangan(r, ncfg)))
    return line + "\n" + r["link"]


def telegram_send(text):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat:
        raise RuntimeError("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID belum diisi.")
    data = urllib.parse.urlencode({"chat_id": chat, "text": text,
                                   "disable_web_page_preview": "true"}).encode("utf-8")
    req = urllib.request.Request(TELEGRAM + "/bot" + token + "/sendMessage", data=data)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            d = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = ""
        try:
            body = e.read().decode("utf-8", "replace")[:300]
        except Exception:
            pass
        raise RuntimeError("Telegram menolak (HTTP %s): %s" % (e.code, body))
    except (urllib.error.URLError, TimeoutError) as e:
        raise RuntimeError("Gagal menghubungi Telegram: %s" % e)
    if not d.get("ok"):
        raise RuntimeError("Telegram menjawab gagal: %s" % json.dumps(d)[:300])
    return True


# ---------------------------------------------------------------- Filter tambahan notifikasi Strat A
def dexscreener_token(http, mint):
    d = http.get_json("https://api.dexscreener.com/latest/dex/tokens/" + mint)
    pairs = [p for p in ((d or {}).get("pairs") or []) if p.get("chainId") == "solana"]
    vol = sum((num((p.get("volume") or {}).get("h24")) or 0) for p in pairs)
    image = any((p.get("info") or {}).get("imageUrl") for p in pairs)
    return {"volume_24h": vol if pairs else None, "has_image": image}


def additional_token_check(http, r, cfg, cache):
    if not cfg.get("enabled", True):
        return []
    mint = r["mint"]
    if mint not in cache:
        cache[mint] = dexscreener_token(http, mint)
    ds = cache[mint]
    fails = []
    if r["mcap"] is None or r["mcap"] < cfg.get("min_market_cap_usd", 250000):
        fails.append("MCap tambahan tidak memenuhi")
    v = ds.get("volume_24h")
    minimum = cfg.get("min_dexscreener_volume_24h_usd", 1000000)
    if v is None:
        fails.append("volume 24 jam DexScreener tidak tersedia")
    elif v < minimum:
        fails.append("volume 24 jam DexScreener %s < %s" % (fmt_usd(v), fmt_usd(minimum)))
    if cfg.get("require_token_image", True) and not (r["has_icon"] or ds.get("has_image")):
        fails.append("token tanpa gambar")
    top10 = r.get("rugcheck", {}).get("top10_holders_pct_excl_pools")
    if top10 is None:
        top10 = r.get("meteora_top_holders_pct")
    if top10 is None:
        fails.append("data Top10 holder tidak tersedia")
    elif top10 >= cfg.get("max_top10_holders_pct", 30):
        fails.append("Top10 holder %s >= %s" % (fmt_pct(top10), fmt_pct(cfg.get("max_top10_holders_pct", 30))))
    return fails


def trend_15m(http, r):
    now = int(time.time())
    # Ambil candle 15 menit langsung dari GeckoTerminal, cadangan dari Meteora 5 menit.
    candles = []
    source = "GeckoTerminal"
    try:
        d = http.get_json(
            "https://api.geckoterminal.com/api/v2/networks/solana/pools/" + r["pool"] + "/ohlcv/minute",
            {"aggregate": 15, "limit": 200, "currency": "token", "token": r["mint"]})
        raw = (((d or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
        for c in raw:
            vals = [num(c[i]) for i in range(1, 5)]
            if None not in vals and min(vals) > 0:
                o, h, l, cl = vals
                candles.append({"t": int(c[0]), "o": o, "h": h, "l": l, "c": cl})
    except (RuntimeError, ValueError, TypeError, KeyError, IndexError, AttributeError) as ex:
        NOTES.append("GeckoTerminal %s: %s; mencoba Meteora." % (r["pool"], str(ex)[:150]))
    candles = sorted([c for c in candles if c["t"] + 900 <= now], key=lambda c: c["t"])
    if len(candles) < 20 or now - (candles[-1]["t"] + 900) > 3600:
        source = "Meteora"
        raw = {}
        end = now
        for i in range(4):
            start = end - 5 * 3600
            d = http.get_json("https://dlmm.datapi.meteora.ag/pools/" + r["pool"] + "/ohlcv",
                              {"timeframe": "5m", "start_time": start, "end_time": end}, ok404=True)
            data = (d or {}).get("data") or []
            for c in data:
                t = int(c["timestamp"])
                vals = [num(c.get(k)) for k in ("open", "high", "low", "close")]
                if None in vals or min(vals) <= 0:
                    continue
                o, h, l, cl = vals
                if r.get("token_side") == "y":
                    o, h, l, cl = 1 / o, 1 / l, 1 / h, 1 / cl
                raw[t] = {"t": t, "o": o, "h": h, "l": l, "c": cl}
            end = start
        groups = {}
        for t in sorted(raw):
            bucket = t - t % 900
            if bucket + 900 > now:
                continue
            c = raw[t]
            if bucket not in groups:
                groups[bucket] = {"t": bucket, "o": c["o"], "h": c["h"], "l": c["l"], "c": c["c"]}
            else:
                g = groups[bucket]
                g["h"] = max(g["h"], c["h"])
                g["l"] = min(g["l"], c["l"])
                g["c"] = c["c"]
        candles = [groups[t] for t in sorted(groups)]
        # Awal potongan pertama mungkin hanya berisi sebagian candle 15 menit.
        if candles and candles[0]["t"] < end:
            candles = candles[1:]
    if len(candles) < 20:
        return {"status": "unknown", "reason": "data candle 15m tidak cukup"}
    if now - (candles[-1]["t"] + 900) > 3600:
        return {"status": "unknown", "reason": "data candle 15m sudah lama"}

    for c in candles:
        body_lo, body_hi = min(c["o"], c["c"]), max(c["o"], c["c"])
        if c["l"] < body_lo * 0.2:
            c["l"] = body_lo
        if c["h"] > body_hi * 5:
            c["h"] = body_hi

    period, mult = 10, 3.0
    tr, atr = [], [None] * len(candles)
    for i, c in enumerate(candles):
        if i == 0:
            tr.append(c["h"] - c["l"])
        else:
            pc = candles[i - 1]["c"]
            tr.append(max(c["h"] - c["l"], abs(c["h"] - pc), abs(c["l"] - pc)))
        if i == period - 1:
            atr[i] = sum(tr[:period]) / period
        elif i >= period:
            atr[i] = (atr[i - 1] * (period - 1) + tr[i]) / period

    lower = upper = None
    direction = 1
    for i in range(period - 1, len(candles)):
        c = candles[i]
        mid = (c["h"] + c["l"]) / 2
        bl, bu = mid - mult * atr[i], mid + mult * atr[i]
        if lower is None:
            lower, upper = bl, bu
            direction = 1
            continue
        prev_close = candles[i - 1]["c"]
        pl, pu = lower, upper
        lower = max(bl, pl) if prev_close > pl else bl
        upper = min(bu, pu) if prev_close < pu else bu
        if direction == -1 and c["c"] > pu:
            direction = 1
        elif direction == 1 and c["c"] < pl:
            direction = -1
    return {"status": "green" if direction == 1 else "red",
            "value": lower if direction == 1 else upper, "source": source}


def apply_additional_filters(http, passed, cfg):
    ep = cfg.get("evilpanda_partial", {})
    trend_cfg = cfg.get("trend_filter", {})
    out, ds_cache = [], {}
    for r in passed:
        fails = []
        try:
            fails.extend(additional_token_check(http, r, ep, ds_cache))
            if not fails and trend_cfg.get("enabled", True):
                tr = trend_15m(http, r)
                r["trend"] = tr
                if tr["status"] == "red":
                    fails.append("Supertrend 15m merah (tren turun)")
                elif tr["status"] != "green":
                    fails.append(tr.get("reason", "tren tidak diketahui"))
        except (RuntimeError, ValueError, TypeError, KeyError, IndexError, AttributeError) as ex:
            fails.append("data tambahan gagal diambil: %s" % str(ex)[:150])
            ERRORS.append("Filter tambahan %s: %s" % (r.get("symbol"), str(ex)[:150]))
        if fails:
            print("  - %s pool %s ditolak filter tambahan: %s" % (r.get("symbol"), r["pool"], "; ".join(fails)))
        else:
            out.append(r)
    return out


# ---------------------------------------------------------------- Scan
def scan(cfg):
    a = cfg["strat_a"]
    uni = cfg.get("universe", {})
    quotes = uni.get("quote_mints", {})
    http = Http(cfg.get("http", {}))
    tf1 = str(a.get("step1_timeframe", "2h")).lower()
    if tf1 not in VALID_TF:
        sys.exit("step1_timeframe tidak valid: %s" % tf1)
    now_ms = time.time() * 1000

    floor = uni.get("min_tvl_or_active_tvl_usd", 5000)
    base = "is_blacklisted=false"
    if a.get("dlmm_only", True):
        base = "pool_type=dlmm && " + base
    print("Mengambil daftar pool DLMM dari Meteora (TVL atau Active TVL >= $%s) ..." % int(floor), flush=True)

    def universe_at(tf):
        m = {}
        for p in fetch_all_pools(http, "%s && tvl>=%s" % (base, floor), tf):
            m[p["pool_address"]] = p
        for p in fetch_all_pools(http, "%s && active_tvl>=%s" % (base, floor), tf):
            m.setdefault(p["pool_address"], p)
        return m

    pools24 = universe_at("24h")
    p_tf1 = pools24 if tf1 == "24h" else universe_at(tf1)
    p_1h = p_tf1 if tf1 == "1h" else universe_at("1h")
    # pool yang tidak ikut di daftar jendela tertentu diambil per alamat
    for tf, m in ((tf1, p_tf1), ("1h", p_1h)):
        missing = [x for x in pools24 if x not in m]
        for i in range(0, len(missing), 20):
            for p in fetch_all_pools(http, "pool_address=[" + ",".join(missing[i:i + 20]) + "]", tf):
                m[p["pool_address"]] = p

    rows, skipped = [], 0
    for addr, p24 in pools24.items():
        tok, side = pick_token(p24, quotes)
        if tok is None:
            skipped += 1
            continue
        p1 = p_tf1.get(addr) or {}
        ph = p_1h.get(addr) or {}
        chg_raw = num(ph.get("fee_tvl_ratio_change_pct"))
        # Meteora kadang mengisi 0 untuk pool muda walau fee tetap masuk: pakai perubahan Fee/Active TVL.
        if chg_raw == 0 and (num(ph.get("fee")) or 0) > 0:
            alt = num(ph.get("fee_active_tvl_ratio_change_pct"))
            chg_raw = alt if alt else None
        other = (p24.get("token_x") if side == "y" else p24.get("token_y")) or {}
        liq_field = a.get("step2_liquidity_field", "tvl")
        rows.append({
            "symbol": tok.get("symbol"), "name": tok.get("name"), "mint": tok.get("address"),
            "pool": addr, "pair": p24.get("name"), "quote": other.get("symbol"),
                    "token_side": side,
                    "has_icon": bool(tok.get("icon")),
                    "meteora_top_holders_pct": num(tok.get("top_holders_pct")),
            "mcap": num(tok.get("market_cap")), "holders": num(tok.get("holders")),
            "pool_age_h": hours_since(p24.get("pool_created_at"), now_ms),
            "s1_volume": num(p1.get("volume")),
            "tvl": num(p24.get("tvl")), "active_tvl": num(p24.get("active_tvl")),
            "fee_active_tvl_pct": num(p1.get("fee_active_tvl_ratio")),
            "liquidity": num(p24.get(liq_field)),
            "volume_24h": num(p24.get("volume")),
            "fee_tvl_1h_pct": num(ph.get("fee_tvl_ratio")),
            # Meteora menyimpan *_change_pct sebagai indeks (100 = tidak berubah)
            "fee_tvl_chg_1h_pct": None if chg_raw is None else chg_raw - 100.0,
            "price_chg_1h_pct": token_price_change_pct(ph, side) if ph else None,
            "link": "https://app.meteora.ag/dlmm/" + addr,
        })

    for r in rows:
        r["step1_pass"], r["step1_fail"] = evaluate_step1(r, a)
        r["step2_pass"], r["step2_fail"] = evaluate_step2(r, a)

    drop_days = a.get("drop_pools_older_than_days")
    if drop_days is not None:
        for r in rows:
            if r["pool_age_h"] is not None and r["pool_age_h"] > drop_days * 24:
                r["step1_pass"] = r["step2_pass"] = False

    mode = str(a.get("require_steps", "both")).lower()
    if mode == "step1_only":
        cand = [r for r in rows if r["step1_pass"]]
    elif mode == "step2_only":
        cand = [r for r in rows if r["step2_pass"]]
    else:
        cand = [r for r in rows if r["step1_pass"] and r["step2_pass"]]

    rc_cfg = cfg.get("rugcheck", {})
    if rc_cfg.get("enabled", True) and cand:
        print("Mengecek RugCheck untuk %s kandidat ..." % len({r["mint"] for r in cand}), flush=True)
        cache = {}
        for r in cand:
            if r["mint"] not in cache:
                cache[r["mint"]] = rugcheck_eval(http, r["mint"], rc_cfg)
            r["rugcheck"] = cache[r["mint"]]
        for r in cand:
            if r["rugcheck"]["status"] == "error":
                ERRORS.append("RugCheck %s: %s" % (r["mint"], "; ".join(r["rugcheck"]["reasons"])))
        passed = [r for r in cand if r["rugcheck"]["status"] == "good"]
    else:
        for r in cand:
            r["rugcheck"] = {"status": "tidak dicek", "reasons": []}
        passed = list(cand)

    passed = apply_additional_filters(http, passed, cfg)
    passed.sort(key=lambda r: -(r["fee_tvl_1h_pct"] or 0))
    stats = {
        "pools_scanned": len(pools24), "quote_pairs_skipped": skipped, "pools_evaluated": len(rows),
        "step1_pass": sum(r["step1_pass"] for r in rows), "step2_pass": sum(r["step2_pass"] for r in rows),
        "candidates_before_rugcheck": len(cand), "passed": len(passed), "mode": mode, "http_calls": http.calls,
    }
    return rows, cand, passed, stats


def print_row(r):
    print("  - %-10s %-12s pool %s | umur %s | MCap %s | holder %s | aTVL %s | F/aTVL2h %s | F/TVL1h %s | chgF/TVL1h %s | harga1h %s | RugCheck %s"
          % ((r["symbol"] or "")[:10], (r["pair"] or "")[:12], r["pool"],
             "-" if r["pool_age_h"] is None else "%.1fj" % r["pool_age_h"], fmt_usd(r["mcap"]),
             "-" if r["holders"] is None else int(r["holders"]), fmt_usd(r["active_tvl"]),
             fmt_pct(r["fee_active_tvl_pct"]), fmt_pct(r["fee_tvl_1h_pct"]), fmt_pct(r["fee_tvl_chg_1h_pct"], True),
             fmt_pct(r["price_chg_1h_pct"], True), r.get("rugcheck", {}).get("status", "-")))


def main():
    with open(os.path.join(HERE, "config.json"), encoding="utf-8-sig") as f:
        cfg = json.load(f)
    ncfg = cfg.get("notifikasi", {})
    dry = env_flag("DRY_RUN")
    now_wib = datetime.now(WIB).strftime("%Y-%m-%d %H:%M WIB")

    if env_flag("TEST_MESSAGE"):
        text = ("Tes notifikasi Screener Strat A berhasil (%s). Kalau pesan ini muncul, bot Telegram sudah tersambung."
                % now_wib)
        if dry:
            print("[DRY RUN] Pesan tes tidak dikirim:\n" + text)
            return 0
        try:
            telegram_send(text)
        except RuntimeError as e:
            print("GAGAL kirim pesan tes:", e)
            return 1
        print("Pesan tes terkirim ke Telegram.")
        return 0

    print("Screener Meteora Strat A - %s%s" % (now_wib, "  [DRY RUN: tidak kirim Telegram]" if dry else ""))
    try:
        rows, cand, passed, stats = scan(cfg)
    except RuntimeError as e:
        print("GAGAL mengambil data:", e)
        return 1

    print("Pool discan: %(pools_scanned)s | dinilai: %(pools_evaluated)s | lolos Step 1: %(step1_pass)s | "
          "lolos Step 2: %(step2_pass)s | kandidat (%(mode)s) sebelum RugCheck: %(candidates_before_rugcheck)s | "
          "LOLOS Strat A: %(passed)s | request HTTP: %(http_calls)s" % stats)

    if cand:
        print("Kandidat sebelum RugCheck:")
        for r in cand:
            print_row(r)
            if r.get("rugcheck", {}).get("status") != "good":
                print("      RugCheck %s: %s" % (r["rugcheck"]["status"], "; ".join(r["rugcheck"].get("reasons") or [])))

    days = ncfg.get("anti_spam_days", 7)
    st = load_state()
    changed = prune_state(st, days)
    # Anti-spam: satu pool hanya dikirim sekali. Kalau anti_spam_per_token aktif, token (mint) yang
    # sudah pernah dikirim lewat pool mana pun juga tidak dikirim lagi, dan dalam satu run hanya
    # pool terbaik (Fee/TVL 1h tertinggi) per token yang dikirim.
    per_token = bool(ncfg.get("anti_spam_per_token", True))
    sent_mints = {v.get("mint") for v in st["sent"].values() if isinstance(v, dict) and v.get("mint")}
    already, new, seen_mints = [], [], set()
    for r in passed:
        if r["pool"] in st["sent"] or (per_token and r["mint"] in sent_mints):
            already.append(r)
        elif per_token and r["mint"] in seen_mints:
            already.append(r)
        else:
            new.append(r)
            seen_mints.add(r["mint"])

    if passed:
        print("Token yang lolos Strat A:")
        for r in passed:
            print_row(r)
    else:
        print("Tidak ada token yang lolos Strat A saat ini.")
    if already:
        print("Sudah pernah dikirim / token sama sudah dikirim (tidak dikirim ulang): %s"
              % ", ".join("%s (%s)" % (r["symbol"], r["pool"]) for r in already))

    rc = 0
    if new:
        limit = int(ncfg.get("max_tokens_per_message", 10) or 10)
        for r in new[:limit]:
            msg = build_message(r, ncfg)
            if dry:
                print("\n[DRY RUN] Pesan yang AKAN dikirim:\n" + msg)
                continue
            try:
                telegram_send(msg)
            except RuntimeError as e:
                print("GAGAL kirim ke Telegram untuk %s: %s" % (r["symbol"], e))
                rc = 1
                continue
            print("Terkirim ke Telegram: %s (%s)" % (r["symbol"], r["pool"]))
            st["sent"][r["pool"]] = {"symbol": r["symbol"], "mint": r["mint"], "sent_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            changed = True
        if len(new) > limit:
            print("%s token lain yang lolos akan dikirim di run berikutnya." % (len(new) - limit))
    elif passed:
        print("Semua token yang lolos sudah pernah dikirim, jadi tidak ada notifikasi baru.")

    if dry:
        print("\n[DRY RUN] state/sent.json tidak diubah.")
    elif changed:
        save_state(st)
        print("state/sent.json diperbarui.")

    for n in NOTES:
        print("Catatan:", n)
    for n in ERRORS:
        print("Error:", n)
    return rc


if __name__ == "__main__":
    sys.exit(main())
