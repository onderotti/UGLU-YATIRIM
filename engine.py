import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import requests

TR_TZ = ZoneInfo("Europe/Istanbul")
DATA_PATH = Path("data/portfolio.json")
CACHE_PATH = Path("data/last_quotes.json")

BIST30_SYMBOLS = [
    "AEFES", "AKBNK", "ALARK", "ARCLK", "ASELS", "ASTOR", "BIMAS", "BRSAN",
    "CIMSA", "DOAS", "EKGYO", "ENKAI", "EREGL", "FROTO", "GARAN", "GUBRF",
    "HEKTS", "ISCTR", "KCHOL", "KONTR", "KRDMD", "MGROS", "ODAS", "OYAKC",
    "PETKM", "PGSUS", "SAHOL", "SASA", "SISE", "TAVHL", "TCELL", "THYAO",
    "TOASO", "TTKOM", "TUPRS", "ULKER", "VAKBN", "VESTL", "YKBNK", "ZOREN",
][:30]

BIST100_EXTRA = [
    "A1CAP", "ADEL", "AGHOL", "AHGAZ", "AKFGY", "AKFYE", "AKSA", "AKSEN",
    "ALFAS", "ALTNY", "ANSGR", "ASUZU", "AYDEM", "BAGFS", "BASGZ", "BERA",
    "BIENY", "BIOEN", "BOBET", "BRYAT", "BTCIM", "BUCIM", "CANTE", "CCOLA",
    "CLEBI", "CVKMD", "CWENE", "DOHOL", "ECILC", "ECZYT", "EGEEN", "ENERY",
    "ENJSA", "EUPWR", "EUREN", "FENER", "GENIL", "GESAN", "GLYHO", "GSDHO",
    "GSRAY", "GWIND", "HALKB", "HEKTS_X", "HLGYO", "HTTBT", "HUNER", "IMASM",
    "INDES", "INFO", "IPEKE", "ISDMR", "ISFIN", "ISGYO", "ISMEN", "IZMDC",
    "KARSN", "KAYSE", "KCAER", "KLSER", "KMPUR", "KOZAA", "KOZAL", "KRVGD",
    "KTSKR", "KZBGY", "LIDER", "MAVI", "MIATK", "MPARK", "OBAMS", "OTKAR",
    "OWNSA", "PATEK", "PASEU", "PSGYO", "QUAGR", "REEDR", "RYSAS", "SDTTR",
    "SMRTG", "SNGYO", "SOKM", "TABGD", "TARKM", "TATEN", "TKFEN", "TMSN",
    "TNZTP", "TRGYO", "TSKB", "TTRAK", "TUKAS", "TURSG", "UFUK", "VERUS",
    "VESBE", "YATAS", "YEOTK", "YYLGD",
]

# Tam 100 hisseli BIST 100 kümesi (ilk 30 BIST 30 ile aynı)
_seen = set()
BIST100_SYMBOLS = []
for s in BIST30_SYMBOLS + BIST100_EXTRA:
    clean = s.replace("_X", "")
    if clean not in _seen:
        _seen.add(clean)
        BIST100_SYMBOLS.append(clean)
    if len(BIST100_SYMBOLS) == 100:
        break

INDEX_SYMBOLS = {
    "XU100": "BIST 100",
    "XU030": "BIST 30",
    "XU050": "BIST 50",
    "XUTUM": "BIST Tüm",
    "XK100": "BIST Katılım 100",
    "XK050": "BIST Katılım 50",
    "XK030": "BIST Katılım 30",
    "XBANK": "BIST Banka",
    "XUSIN": "BIST Sınai",
    "XHIZM": "BIST Hizmetler",
    "XMALI": "BIST Mali",
    "XUTEK": "BIST Teknoloji",
    "XGMYO": "BIST GYO",
    "XHOLD": "BIST Holding ve Yatırım",
    "XKMYA": "BIST Kimya, Petrol, Plastik",
    "XMANA": "BIST Ana Metal",
    "XULAS": "BIST Ulaştırma",
    "XSPOR": "BIST Spor",
    "XSGRT": "BIST Sigorta",
    "XILTM": "BIST İletişim",
    "XGIDA": "BIST Gıda, İçecek",
    "XTAST": "BIST Taş, Toprak",
    "XTRZM": "BIST Turizm",
    "XELKT": "BIST Elektrik",
    "XAKUR": "BIST Kurumsal Yönetim",
    "XSRDK": "BIST Sürdürülebilirlik",
    "XTEMT": "BIST Temettü",
    "XTMTU": "BIST Temettü 25",
}

VARLIK_META = {
    "GRAM_ALTIN": ("Gram Altın", "₺", "gold", None),
    "ONS_ALTIN": ("Ons Altın", "$", "gold", "GC%3DF"),
    "GRAM_GUMUS": ("Gram Gümüş", "₺", "gold", None),
    "ONS_GUMUS": ("Ons Gümüş", "$", "gold", "SI%3DF"),
    "BRENT": ("Brent Petrol", "$", "gold", "BZ%3DF"),
    "USDTRY": ("USD/TRY", "₺", "gold", "USDTRY%3DX"),
    "EURTRY": ("EUR/TRY", "₺", "gold", "EURTRY%3DX"),
    "BTC": ("Bitcoin", "$", "crypto", "cg:bitcoin"),
    "ETH": ("Ethereum", "$", "crypto", "cg:ethereum"),
}

ASSETS: dict[str, dict] = {}
for sym, name in INDEX_SYMBOLS.items():
    ASSETS[sym] = {"name": name, "lists": ["INDEX"], "unit": "", "market": "index", "yf": f"%5E{sym}.IS"}

for sym in BIST100_SYMBOLS:
    lists = ["BIST100"] + (["BIST30"] if sym in BIST30_SYMBOLS else [])
    ASSETS[sym] = {"name": sym, "lists": lists, "unit": "₺", "market": "bist", "yf": f"{sym}.IS"}

for sym, (name, unit, market, yf_t) in VARLIK_META.items():
    ASSETS[sym] = {"name": name, "lists": ["VARLIK"], "unit": unit, "market": market, "yf": yf_t}

FALLBACK_BASE = {
    "XU100": (10929.59, -1.52),
    "XU030": (13855.29, -1.42),
    "GRAM_ALTIN": (3125.40, 0.85),
    "ONS_ALTIN": (2634.10, -0.24),
    "GRAM_GUMUS": (36.80, 0.40),
    "ONS_GUMUS": (31.10, -0.15),
    "BRENT": (73.40, -0.60),
    "USDTRY": (35.18, 0.19),
    "EURTRY": (36.84, 0.31),
    "BTC": (96420.0, 1.72),
    "ETH": (3412.0, -0.58),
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
        r = requests.get(url, timeout=4, headers=HEADERS)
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

def get_quotes(symbols: list[str] | None = None) -> dict:
    now = datetime.now(TR_TZ)
    cache = load_cache()
    target_syms = symbols if symbols is not None else list(ASSETS.keys())
    cg = fetch_coingecko() if any(s in ("BTC", "ETH") for s in target_syms) else {}
    yf_cache: dict[str, tuple[float, float] | None] = {}
    out = dict(cache)
    changed = False

    for sym in target_syms:
        if sym not in ASSETS:
            continue
        meta = ASSETS[sym]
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
                price, day_pct = FALLBACK_BASE.get(sym, (100.0, 0.0))

        entry = {
            "price": round(float(price), 4 if sym in ("USDTRY", "EURTRY") else 2),
            "day_pct": round(float(day_pct), 2),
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
    total_qty = sum(int(l["qty"]) for l in lots)
    total_cost = sum(int(l["qty"]) * float(l["price"]) for l in lots)
    avg_cost = (total_cost / total_qty) if total_qty else 0.0
    market_val = total_qty * current_price
    unrealized = market_val - total_cost
    return {"qty": total_qty, "avg_cost": avg_cost, "market_val": market_val, "unrealized": unrealized}

def preview_fifo_sell(lots: list[dict], sell_qty: int, sell_price: float) -> float:
    rem, pnl = sell_qty, 0.0
    for l in lots:
        if rem <= 0:
            break
        q = int(l["qty"])
        take = min(q, rem)
        pnl += take * (sell_price - float(l["price"]))
        rem -= take
    return pnl

def apply_fifo_sell(lots: list[dict], sell_qty: int, sell_price: float) -> tuple[list[dict], float]:
    rem, pnl = sell_qty, 0.0
    new_lots = []
    for l in lots:
        if rem <= 0:
            new_lots.append(l)
            continue
        q = int(l["qty"])
        take = min(q, rem)
        pnl += take * (sell_price - float(l["price"]))
        left = q - take
        if left > 0:
            new_lots.append({**l, "qty": left})
        rem -= take
    return new_lots, pnl

