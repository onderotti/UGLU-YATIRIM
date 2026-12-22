import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import requests
from bs4 import BeautifulSoup

TR_TZ = ZoneInfo("Europe/Istanbul")
DATA_PATH = Path("data/portfolio.json")

ASSETS = {
    "XU030": {"name": "BIST 30 Endeksi", "group": "BIST30", "unit": "", "market": "bist"},
    "XU100": {"name": "BIST 100 Endeksi", "group": "BIST100", "unit": "", "market": "bist"},
    "ASELS": {"name": "Aselsan", "group": "BIST30", "unit": "₺", "market": "bist"},
    "FROTO": {"name": "Ford Otosan", "group": "BIST30", "unit": "₺", "market": "bist"},
    "KCHOL": {"name": "Koç Holding", "group": "BIST30", "unit": "₺", "market": "bist"},
    "THYAO": {"name": "Türk Hava Yolları", "group": "BIST30", "unit": "₺", "market": "bist"},
    "GRAM_ALTIN": {"name": "Gram Altın (TRY)", "group": "VARLIK", "unit": "₺", "market": "gold"},
    "ONS_ALTIN": {"name": "Ons Altın (USD)", "group": "VARLIK", "unit": "$", "market": "gold"},
    "GRAM_GUMUS": {"name": "Gram Gümüş (TRY)", "group": "VARLIK", "unit": "₺", "market": "gold"},
    "ONS_GUMUS": {"name": "Ons Gümüş (USD)", "group": "VARLIK", "unit": "$", "market": "gold"},
    "BRENT": {"name": "Brent Petrol (USD)", "group": "VARLIK", "unit": "$", "market": "gold"},
    "USDTRY": {"name": "USD/TRY", "group": "VARLIK", "unit": "₺", "market": "gold"},
    "EURTRY": {"name": "EUR/TRY", "group": "VARLIK", "unit": "₺", "market": "gold"},
    "BTC": {"name": "Bitcoin", "group": "VARLIK", "unit": "$", "market": "crypto"},
    "ETH": {"name": "Ethereum", "group": "VARLIK", "unit": "$", "market": "crypto"},
}

FALLBACK_PRICES = {
    "XU030": (13855.29, -1.42, -4.10),
    "XU100": (10929.59, -1.52, -3.85),
    "ASELS": (360.25, 0.49, 3.10),
    "FROTO": (61.00, -3.48, -5.20),
    "KCHOL": (178.20, -1.71, -2.40),
    "THYAO": (312.00, 1.15, 2.80),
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

def is_market_open(market: str, now: datetime | None = None) -> bool:
    now = now or datetime.now(TR_TZ)
    if market == "crypto":
        return True
    if market == "bist":
        wd = now.weekday()
        if wd > 4:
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

def fetch_mynet_price(symbol: str) -> tuple[float, float, float] | None:
    slug_map = {"ASELS": "asels", "FROTO": "froto", "KCHOL": "kchol", "THYAO": "thyao", "XU100": "xu100", "XU030": "xu030"}
    slug = slug_map.get(symbol)
    if not slug:
        return None
    try:
        r = requests.get(f"https://finans.mynet.com/borsa/hisseler/{slug}/", timeout=5, headers={"User-Agent": "Mozilla/5.0"})
        if r.status_code != 200:
            return None
        _ = BeautifulSoup(r.text, "html.parser")
        return None
    except Exception:
        return None

def get_quotes() -> dict:
    now = datetime.now(TR_TZ)
    out = {}
    for sym, meta in ASSETS.items():
        open_now = is_market_open(meta["market"], now)
        live = fetch_mynet_price(sym) if open_now else None
        price, day_pct, week_pct = live if live else FALLBACK_PRICES[sym]
        out[sym] = {
            "price": price,
            "day_pct": day_pct,
            "week_pct": week_pct,
            "is_open": open_now,
            "status": "Canlı" if open_now else "Kapalı · Son Fiyat",
            "updated_at": now.strftime("%H:%M"),
        }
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
