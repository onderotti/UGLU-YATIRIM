import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import requests

TR_TZ = ZoneInfo("Europe/Istanbul")
DATA_PATH = Path("data/portfolio.json")
CACHE_PATH = Path("data/last_quotes.json")

ASSETS = {
    # Sadece Endeksler
    "XU030": {"name": "BIST 30 Endeksi", "group": "INDEX", "unit": "", "market": "index", "yf": "%5EXU030.IS"},
    "XU100": {"name": "BIST 100 Endeksi", "group": "INDEX", "unit": "", "market": "index", "yf": "%5EXU100.IS"},
    # BIST 30 / BIST 100 Hisseleri
    "ASELS": {"name": "Aselsan", "group": "BIST30", "unit": "₺", "market": "bist", "yf": "ASELS.IS"},
    "FROTO": {"name": "Ford Otosan", "group": "BIST30", "unit": "₺", "market": "bist", "yf": "FROTO.IS"},
    "KCHOL": {"name": "Koç Holding", "group": "BIST30", "unit": "₺", "market": "bist", "yf": "KCHOL.IS"},
    "THYAO": {"name": "Türk Hava Yolları", "group": "BIST30", "unit": "₺", "market": "bist", "yf": "THYAO.IS"},
    "ISCTR": {"name": "İş Bankası (C)", "group": "BIST30", "unit": "₺", "market": "bist", "yf": "ISCTR.IS"},
    # Varlıklar (Altın S1 yok, kripto sadece BTC & ETH)
    "GRAM_ALTIN": {"name": "Gram Altın", "group": "VARLIK", "unit": "₺", "market": "gold", "yf": None},
    "ONS_ALTIN": {"name": "Ons Altın", "group": "VARLIK", "unit": "$", "market": "gold", "yf": "GC%3DF"},
    "GRAM_GUMUS": {"name": "Gram Gümüş", "group": "VARLIK", "unit": "₺", "market": "gold", "yf": None},
    "ONS_GUMUS": {"name": "Ons Gümüş", "group": "VARLIK", "unit": "$", "market": "gold", "yf": "SI%3DF"},
    "BRENT": {"name": "Brent Petrol", "group": "VARLIK", "unit": "$", "market": "gold", "yf": "BZ%3DF"},
    "USDTRY": {"name": "USD/TRY", "group": "VARLIK", "unit": "₺", "market": "gold", "yf": "USDTRY%3DX"},
    "EURTRY": {"name": "EUR/TRY", "group": "VARLIK", "unit": "₺", "market": "gold", "yf": "EURTRY%3DX"},
    "BTC": {"name": "Bitcoin", "group": "VARLIK", "unit": "$", "market": "crypto", "yf": "cg:bitcoin"},
    "ETH": {"name": "Ethereum", "group": "VARLIK", "unit": "$", "market": "crypto", "yf": "cg:ethereum"},
}

FALLBACK_PRICES = {
    "XU030": (13855.29, -1.42, -4.10),
    "XU100": (10929.59, -1.52, -3.85),
    "ASELS": (360.25, 0.49, 3.10),
    "FROTO": (61.00, -3.48, -5.20),
    "KCHOL": (178.20, -1.71, -2.40),
    "THYAO": (312.00, 1.15, 2.80),
    "ISCTR": (11.23, -1.66, -2.10),
    "GRAM_ALTIN": (3125.40, 0.85, 2.15),
    "ONS_ALTIN": (2634.10, -0.24, 0.90),
    "GRAM_GUMUS": (36.80, 0.40, 1.60),
    "ONS_GUMUS": (31.10, -0.15, 0.70),
    "BRENT": (73.40, -0.60, -1.20),
    "USDTRY": (35.18, 0.19, 0.55),
    "EURTRY": (36.84, 0.31, 0.72),
    "BTC": (96420.0, 1.72, 6.40),
    "ETH": (3412.0, -0.58, 3.20),
}

HEADERS = {"User-Agent": "Mozilla/5.0"}

def is_market_open(market: str, now: datetime | None = None) -> bool:
    now = now or datetime.now(TR_TZ)
    if market == "crypto":
        return True
    if market in ("bist", "index"):
        if now.weekday() > 4:
            return False
        mins = now.hour * 60 + now.minute
        return (9 * 60) <= mins <= (19 * 60)
    return True

def load_state() -> dict:
    if not DATA_PATH.exists():
        DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
        state = {"favorites": [], "alarms": [], "lots": {}, "realized_pnl": []}
        save_state(state)
        return state
    state = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    state.setdefault("favorites", [])
    state.setdefault("alarms", [])
    state.setdefault("lots", {})
    state.setdefault("realized_pnl", [])
    return state

def save_state(state: dict) -> None:
    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    DATA_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

def load_cache() -> dict:
    if CACHE_PATH.exists():
        try:
            return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}

def save_cache(cache: dict) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")

def fetch_coingecko() -> dict[str, tuple[float, float]]:
    try:
        r = requests.get(
            "https://api.coingecko.com/api/v3/simple/price",
            params={"ids": "bitcoin,ethereum", "vs_currencies": "usd", "include_24hr_change": "true"},
            timeout=5,
            headers=HEADERS,
        )
        if r.status_code != 200:
            return {}
        d = r.json()
        out = {}
        if "bitcoin" in d:
            out["BTC"] = (float(d["bitcoin"]["usd"]), float(d["bitcoin"].get("usd_24h_change") or 0.0))
        if "ethereum" in d:
            out["ETH"] = (float(d["ethereum"]["usd"]), float(d["ethereum"].get("usd_24h_change") or 0.0))
        return out
    except Exception:
        return {}

def fetch_yf_chart(ticker: str) -> tuple[float, float] | None:
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=5d&interval=1d"
        r = requests.get(url, timeout=5, headers=HEADERS)
        if r.status_code != 200:
            return None
        meta = r.json().get("chart", {}).get("result", [{}])[0].get("meta", {})
        px = meta.get("regularMarketPrice")
        prev = meta.get("chartPreviousClose") or meta.get("previousClose")
        if isinstance(px, (int, float)) and px > 0:
            pct = ((px - prev) / prev * 100.0) if (isinstance(prev, (int, float)) and prev > 0) else 0.0
            return float(px), float(pct)
    except Exception:
        return None
    return None

def get_quotes() -> dict:
    now = datetime.now(TR_TZ)
    cache = load_cache()
    cg = fetch_coingecko()
    yf_cache: dict[str, tuple[float, float] | None] = {}
    out = {}
    changed = False

    for sym, meta in ASSETS.items():
        open_now = is_market_open(meta["market"], now)
        cached = cache.get(sym)
        price = day_pct = None
        source = "fallback"

        if sym in cg:
            price, day_pct = cg[sym]
            source = "coingecko"
        elif meta["yf"]:
            t = meta["yf"]
            if t not in yf_cache:
                yf_cache[t] = fetch_yf_chart(t)
            res = yf_cache[t]
            if res:
                price, day_pct = res
                source = "yf_chart"

        if price is None and sym in ("GRAM_ALTIN", "GRAM_GUMUS"):
            ons_key = "GC%3DF" if sym == "GRAM_ALTIN" else "SI%3DF"
            if ons_key not in yf_cache:
                yf_cache[ons_key] = fetch_yf_chart(ons_key)
            if "USDTRY%3DX" not in yf_cache:
                yf_cache["USDTRY%3DX"] = fetch_yf_chart("USDTRY%3DX")
            ons_res, fx_res = yf_cache.get(ons_key), yf_cache.get("USDTRY%3DX")
            if ons_res and fx_res:
                price = (ons_res[0] * fx_res[0]) / 31.1034768
                day_pct = fx_res[1]
                source = "calc"

        if price is None:
            if cached:
                price, day_pct = cached["price"], cached["day_pct"]
                source = "cache"
            else:
                price, day_pct, _ = FALLBACK_PRICES[sym]

        week_pct = cached.get("week_pct", day_pct) if cached else day_pct
        entry = {
            "price": round(float(price), 4 if sym in ("USDTRY", "EURTRY") else 2),
            "day_pct": round(float(day_pct), 2),
            "week_pct": round(float(week_pct), 2),
            "is_open": open_now,
            "status": "Canlı" if open_now else "Kapalı · Son Fiyat",
            "source": source,
            "updated_at": now.strftime("%H:%M"),
        }
        out[sym] = entry
        if source in ("coingecko", "yf_chart", "calc"):
            cache[sym] = entry
            changed = True

    if changed:
        save_cache(cache)
    return out

def fifo_summary(lots: list[dict], current_price: float) -> dict:
    total_qty = sum(l["qty"] for l in lots)
    total_cost = sum(l["qty"] * l["price"] for l in lots)
    avg_cost = (total_cost / total_qty) if total_qty else 0.0
    market_val = total_qty * current_price
    unrealized = market_val - total_cost
    return {"qty": total_qty, "avg_cost": avg_cost, "market_val": market_val, "unrealized": unrealized}

def preview_fifo_sell(lots: list[dict], sell_qty: float, sell_price: float) -> float:
    rem, pnl = sell_qty, 0.0
    for l in lots:
        if rem <= 0:
            break
        take = min(l["qty"], rem)
        pnl += take * (sell_price - l["price"])
        rem -= take
    return pnl

def apply_fifo_sell(lots: list[dict], sell_qty: float, sell_price: float) -> tuple[list[dict], float]:
    rem, pnl = sell_qty, 0.0
    new_lots = []
    for l in lots:
        if rem <= 0:
            new_lots.append(l)
            continue
        take = min(l["qty"], rem)
        pnl += take * (sell_price - l["price"])
        left = l["qty"] - take
        if left > 0:
            new_lots.append({**l, "qty": left})
        rem -= take
    return new_lots, pnl
