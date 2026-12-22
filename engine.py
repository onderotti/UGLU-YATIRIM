import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import requests
from bs4 import BeautifulSoup

TR_TZ = ZoneInfo("Europe/Istanbul")
DATA_PATH = Path("data/portfolio.json")
CACHE_PATH = Path("data/last_quotes.json")

ASSETS = {
    "XU030": {"name": "BIST 30 Endeksi", "group": "BIST30", "unit": "", "market": "bist", "yf": "XU030.IS", "mynet": "xu030"},
    "XU100": {"name": "BIST 100 Endeksi", "group": "BIST100", "unit": "", "market": "bist", "yf": "XU100.IS", "mynet": "xu100"},
    "ASELS": {"name": "Aselsan", "group": "BIST30", "unit": "₺", "market": "bist", "yf": "ASELS.IS", "mynet": "asels"},
    "FROTO": {"name": "Ford Otosan", "group": "BIST30", "unit": "₺", "market": "bist", "yf": "FROTO.IS", "mynet": "froto"},
    "KCHOL": {"name": "Koç Holding", "group": "BIST30", "unit": "₺", "market": "bist", "yf": "KCHOL.IS", "mynet": "kchol"},
    "THYAO": {"name": "Türk Hava Yolları", "group": "BIST30", "unit": "₺", "market": "bist", "yf": "THYAO.IS", "mynet": "thyao"},
    "ISCTR": {"name": "İş Bankası (C)", "group": "BIST30", "unit": "₺", "market": "bist", "yf": "ISCTR.IS", "mynet": "isctr"},
    "GRAM_ALTIN": {"name": "Gram Altın (TRY)", "group": "VARLIK", "unit": "₺", "market": "gold", "yf": None, "mynet": None},
    "ONS_ALTIN": {"name": "Ons Altın (USD)", "group": "VARLIK", "unit": "$", "market": "gold", "yf": "GC=F", "mynet": None},
    "GRAM_GUMUS": {"name": "Gram Gümüş (TRY)", "group": "VARLIK", "unit": "₺", "market": "gold", "yf": None, "mynet": None},
    "ONS_GUMUS": {"name": "Ons Gümüş (USD)", "group": "VARLIK", "unit": "$", "market": "gold", "yf": "SI=F", "mynet": None},
    "BRENT": {"name": "Brent Petrol (USD)", "group": "VARLIK", "unit": "$", "market": "gold", "yf": "BZ=F", "mynet": None},
    "USDTRY": {"name": "USD/TRY", "group": "VARLIK", "unit": "₺", "market": "gold", "yf": "TRY=X", "mynet": None},
    "EURTRY": {"name": "EUR/TRY", "group": "VARLIK", "unit": "₺", "market": "gold", "yf": "EURTRY=X", "mynet": None},
    "BTC": {"name": "Bitcoin", "group": "VARLIK", "unit": "$", "market": "crypto", "yf": "BTC-USD", "mynet": None},
    "ETH": {"name": "Ethereum", "group": "VARLIK", "unit": "$", "market": "crypto", "yf": "ETH-USD", "mynet": None},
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

HEADERS = {"User-Agent": "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/124.0 Mobile Safari/537.36"}

def is_market_open(market: str, now: datetime | None = None) -> bool:
    now = now or datetime.now(TR_TZ)
    if market == "crypto":
        return True
    if market == "bist":
        if now.weekday() > 4:
            return False
        mins = now.hour * 60 + now.minute
        return (9 * 60) <= mins <= (19 * 60)
    return True

def load_state() -> dict:
    if not DATA_PATH.exists():
        DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
        state = {"favorites": ["XU030", "XU100", "GRAM_ALTIN", "ONS_ALTIN", "ASELS"], "alarms": [], "lots": {}, "realized_pnl": []}
        save_state(state)
        return state
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))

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

def _parse_tr_number(s: str) -> float | None:
    s = s.strip().replace(".", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None

def fetch_mynet(slug: str) -> tuple[float, float] | None:
    try:
        r = requests.get(f"https://finans.mynet.com/borsa/hisseler/{slug}/", timeout=5, headers=HEADERS)
        if r.status_code != 200:
            return None
        soup = BeautifulSoup(r.text, "html.parser")
        for sel in ["[data-price]", ".price-box", ".stock-price", "span.price"]:
            el = soup.select_one(sel)
            if el:
                val = _parse_tr_number(el.get("data-price") or el.get_text())
                if val and val > 0:
                    return val, 0.0
        m = re.search(r'"lastPrice"\s*:\s*"?([\d.,]+)"?', r.text)
        if m:
            val = _parse_tr_number(m.group(1))
            if val and val > 0:
                return val, 0.0
    except Exception:
        return None
    return None

def fetch_yahoo_batch(symbols: list[str]) -> dict[str, tuple[float, float, float]]:
    if not symbols:
        return {}
    out = {}
    try:
        url = "https://query1.finance.yahoo.com/v7/finance/quote"
        r = requests.get(url, params={"symbols": ",".join(symbols)}, timeout=6, headers=HEADERS)
        if r.status_code != 200:
            return out
        rows = r.json().get("quoteResponse", {}).get("result", [])
        for row in rows:
            sym = row.get("symbol")
            price = row.get("regularMarketPrice")
            if sym and isinstance(price, (int, float)) and price > 0:
                day_pct = float(row.get("regularMarketChangePercent") or 0.0)
                week_pct = float(row.get("regularMarketChangePercent") or 0.0)
                out[sym] = (float(price), day_pct, week_pct)
    except Exception:
        return out
    return out

def get_quotes() -> dict:
    now = datetime.now(TR_TZ)
    cache = load_cache()
    yf_keys = [v["yf"] for v in ASSETS.values() if v["yf"]]
    yf_data = fetch_yahoo_batch(yf_keys)

    out = {}
    changed_cache = False

    for sym, meta in ASSETS.items():
        open_now = is_market_open(meta["market"], now)
        cached = cache.get(sym)

        if not open_now and cached:
            out[sym] = {
                **cached,
                "is_open": False,
                "status": "Kapalı · Son Fiyat",
            }
            continue

        price = day_pct = week_pct = None
        source = "fallback"

        if sym == "GRAM_ALTIN" and "GC=F" in yf_data and "TRY=X" in yf_data:
            ons_usd, _, _ = yf_data["GC=F"]
            usd_try, day_pct, _ = yf_data["TRY=X"]
            price = (ons_usd * usd_try) / 31.1034768
            week_pct = cached.get("week_pct", 0.0) if cached else 0.0
            source = "yf_calc"
        elif sym == "GRAM_GUMUS" and "SI=F" in yf_data and "TRY=X" in yf_data:
            ons_usd, _, _ = yf_data["SI=F"]
            usd_try, day_pct, _ = yf_data["TRY=X"]
            price = (ons_usd * usd_try) / 31.1034768
            week_pct = cached.get("week_pct", 0.0) if cached else 0.0
            source = "yf_calc"
        else:
            if meta["mynet"] and open_now:
                m_res = fetch_mynet(meta["mynet"])
                if m_res:
                    price, day_pct = m_res
                    week_pct = cached.get("week_pct", 0.0) if cached else 0.0
                    source = "mynet"
            if price is None and meta["yf"] and meta["yf"] in yf_data:
                price, day_pct, week_pct = yf_data[meta["yf"]]
                source = "yf"

        if price is None:
            if cached:
                price = cached["price"]
                day_pct = cached["day_pct"]
                week_pct = cached["week_pct"]
                source = "cache"
            else:
                price, day_pct, week_pct = FALLBACK_PRICES[sym]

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
        if source in ("mynet", "yf", "yf_calc"):
            cache[sym] = entry
            changed_cache = True

    if changed_cache:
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
    rem = sell_qty
    pnl = 0.0
    for l in lots:
        if rem <= 0:
            break
        take = min(l["qty"], rem)
        pnl += take * (sell_price - l["price"])
        rem -= take
    return pnl

def apply_fifo_sell(lots: list[dict], sell_qty: float, sell_price: float) -> tuple[list[dict], float]:
    rem = sell_qty
    pnl = 0.0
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

