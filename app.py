import datetime
import json
import os
import re
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import yfinance as yf
from bs4 import BeautifulSoup

# ---------------------------------------------------------------------------
# SAYFA & TEMA AYARLARI (Temiz Beyaz / Midas Tarzı)
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Ulu Yatırım",
    page_icon="📈",
    layout="centered",
    initial_sidebar_state="collapsed",
)

IST = ZoneInfo("Europe/Istanbul")
DATA_FILE = "data/portfolio_state.json"

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        background-color: #FFFFFF !important;
        color: #111827 !important;
    }
    .stApp { background-color: #FFFFFF; }
    .block-container {
        max-width: 480px;
        padding: 0.65rem 0.85rem 2.5rem 0.85rem;
    }
    /* Radio / accent turuncu */
    div[role="radiogroup"] label[data-checked="true"] > div:first-child {
        border-color: #F97316 !important;
        background-color: #F97316 !important;
    }
    .top-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 4px 0 8px 0;
        gap: 8px;
    }
    .brand-title {
        font-size: 1.2rem;
        font-weight: 700;
        letter-spacing: -0.02em;
        color: #111827;
    }
    .market-pill {
        font-size: 0.68rem;
        font-weight: 600;
        padding: 3px 8px;
        border-radius: 999px;
        white-space: nowrap;
    }
    .pill-open { background: #ECFDF5; color: #059669; }
    .pill-closed { background: #F3F4F6; color: #6B7280; }

    .detail-head {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        padding: 4px 0 6px 0;
        border-bottom: 1px solid #F3F4F6;
    }
    .detail-title-wrap { text-align: center; flex: 1; min-width: 0; }
    .detail-sym { font-size: 1rem; font-weight: 700; color: #111827; line-height: 1.1; }
    .detail-name { font-size: 0.72rem; color: #6B7280; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

    .pnl-card {
        background: #F9FAFB;
        border: 1px solid #E5E7EB;
        border-radius: 14px;
        padding: 12px 14px;
        margin-bottom: 10px;
    }
    .pnl-label { font-size: 0.74rem; color: #6B7280; font-weight: 500; }
    .pnl-value { font-size: 1.3rem; font-weight: 700; color: #111827; }
    .pos { color: #059669 !important; font-weight: 600; }
    .neg { color: #DC2626 !important; font-weight: 600; }
    .neu { color: #6B7280 !important; font-weight: 600; }

    .asset-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 9px 2px;
        border-bottom: 1px solid #F3F4F6;
    }
    .asset-sym { font-size: 0.94rem; font-weight: 700; color: #111827; line-height: 1.15; }
    .asset-name { font-size: 0.72rem; color: #6B7280; }
    .asset-price { font-size: 0.94rem; font-weight: 700; color: #111827; text-align: right; }
    .asset-chg { font-size: 0.74rem; font-weight: 600; text-align: right; }

    .stat-grid {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 8px;
        margin: 6px 0 10px 0;
    }
    .stat-box {
        background: #F9FAFB;
        border: 1px solid #E5E7EB;
        border-radius: 10px;
        padding: 8px 10px;
    }
    .stat-k { font-size: 0.72rem; color: #6B7280; font-weight: 600; }
    .stat-v { font-size: 0.95rem; font-weight: 700; color: #111827; margin-top: 2px; }

    .ta-grid {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 8px;
        margin-top: 8px;
    }
    .ta-cell {
        border: 1px solid #E5E7EB;
        border-radius: 10px;
        padding: 8px 10px;
        background: #FFFFFF;
    }
    .ta-lbl { font-size: 0.7rem; color: #6B7280; }
    .ta-val { font-size: 0.92rem; font-weight: 700; color: #111827; margin-top: 2px; }

    .tip-wrap {
        position: relative;
        display: inline-flex;
        align-items: center;
        gap: 4px;
        cursor: help;
    }
    .tip-icon {
        display: inline-flex;
        justify-content: center;
        align-items: center;
        width: 14px;
        height: 14px;
        font-size: 9px;
        border-radius: 50%;
        border: 1px solid #9CA3AF;
        color: #6B7280;
        font-weight: 700;
    }
    .tip-box {
        visibility: hidden;
        opacity: 0;
        position: absolute;
        bottom: 135%;
        left: 0;
        width: 210px;
        background: #111827;
        color: #FFFFFF;
        font-size: 0.69rem;
        line-height: 1.35;
        padding: 7px 9px;
        border-radius: 8px;
        z-index: 999;
        transition: opacity 0.12s ease;
        pointer-events: none;
    }
    .tip-wrap:active .tip-box,
    .tip-wrap:hover .tip-box {
        visibility: visible;
        opacity: 1;
    }

    div.stButton > button[kind="primary"] {
        background-color: #F97316 !important;
        border-color: #F97316 !important;
        color: #FFFFFF !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
    }
    div.stButton > button {
        border-radius: 10px !important;
        font-size: 0.78rem !important;
        padding: 0.32rem 0.55rem !important;
        white-space: nowrap !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# VARLIK KATALOĞU
# ---------------------------------------------------------------------------
BIST30 = {
    "AKBNK": ("Akbank", "AKBNK.IS"),
    "ASELS": ("Aselsan", "ASELS.IS"),
    "BIMAS": ("BİM Mağazalar", "BIMAS.IS"),
    "DOHOL": ("Doğan Holding", "DOHOL.IS"),
    "EKGYO": ("Emlak Konut GYO", "EKGYO.IS"),
    "EREGL": ("Ereğli Demir Çelik", "EREGL.IS"),
    "FROTO": ("Ford Otosan", "FROTO.IS"),
    "GARAN": ("Garanti BBVA", "GARAN.IS"),
    "HEKTS": ("Hektaş", "HEKTS.IS"),
    "ISCTR": ("İş Bankası (C)", "ISCTR.IS"),
    "KCHOL": ("Koç Holding", "KCHOL.IS"),
    "KOZAL": ("Koza Altın", "KOZAL.IS"),
    "KRDMD": ("Kardemir (D)", "KRDMD.IS"),
    "MGROS": ("Migros", "MGROS.IS"),
    "ODAS": ("Odaş Elektrik", "ODAS.IS"),
    "OYAKC": ("Oyak Çimento", "OYAKC.IS"),
    "PETKM": ("Petkim", "PETKM.IS"),
    "PGSUS": ("Pegasus", "PGSUS.IS"),
    "SAHOL": ("Sabancı Holding", "SAHOL.IS"),
    "SASA": ("Sasa Polyester", "SASA.IS"),
    "SISE": ("Şişecam", "SISE.IS"),
    "TCELL": ("Turkcell", "TCELL.IS"),
    "THYAO": ("Türk Hava Yolları", "THYAO.IS"),
    "TOASO": ("Tofaş Oto", "TOASO.IS"),
    "TUPRS": ("Tüpraş", "TUPRS.IS"),
    "YKBNK": ("Yapı Kredi", "YKBNK.IS"),
}

INDICES = {
    "XU100": ("BIST 100", "XU100.IS"),
    "XU030": ("BIST 30", "XU030.IS"),
    "XBANK": ("BIST Banka", "XBANK.IS"),
    "XUSIN": ("BIST Sınai", "XUSIN.IS"),
}

ASSETS = {
    "BTC": ("Bitcoin", "BTC-USD", "USD"),
    "ETH": ("Ethereum", "ETH-USD", "USD"),
    "USDTRY": ("Dolar / TL", "USDTRY=X", "TRY"),
    "EURTRY": ("Euro / TL", "EURTRY=X", "TRY"),
    "XAUUSD": ("Ons Altın", "GC=F", "USD"),
    "GAUTRY": ("Gram Altın", "HAREM:GRAM", "TRY"),
    "CEYREK": ("Çeyrek Altın", "HAREM:CEYREK", "TRY"),
    "YARIM": ("Yarım Altın", "HAREM:YARIM", "TRY"),
    "TAM": ("Tam Altın", "HAREM:TAM", "TRY"),
}

ALL_CATALOG = {}
for k, (n, t) in BIST30.items():
    ALL_CATALOG[k] = {"name": n, "ticker": t, "group": "BIST 30", "ccy": "TRY"}
for k, (n, t) in INDICES.items():
    ALL_CATALOG[k] = {"name": n, "ticker": t, "group": "Endeks", "ccy": "PUAN"}
for k, (n, t, c) in ASSETS.items():
    ALL_CATALOG[k] = {"name": n, "ticker": t, "group": "Varlık", "ccy": c}

# ---------------------------------------------------------------------------
# DURUM YÖNETİMİ (KALICI DOSYA + FIFO)
# ---------------------------------------------------------------------------
def default_state():
    return {
        "favorites": [],
        "lots": {},
        "realized_pnl": {},
        "alerts": [],
    }


def load_state():
    for path in (DATA_FILE, "portfolio_state.json"):
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for k, v in default_state().items():
                    data.setdefault(k, v)
                return data
            except Exception:
                pass
    return default_state()


def save_state(state):
    try:
        os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


if "state" not in st.session_state:
    st.session_state.state = load_state()
if "selected_sym" not in st.session_state:
    st.session_state.selected_sym = None
if "show_search" not in st.session_state:
    st.session_state.show_search = False


def is_market_open():
    now = datetime.datetime.now(IST)
    if now.weekday() >= 5:
        return False
    return datetime.time(9, 0) <= now.time() <= datetime.time(19, 0)


# ---------------------------------------------------------------------------
# VERİ ÇEKME (yfinance + haremaltin.com)
# ---------------------------------------------------------------------------
def _parse_tr_float(val):
    if val is None:
        return None
    s = str(val).strip().replace(".", "").replace(",", ".")
    s = re.sub(r"[^0-9.\-]", "", s)
    try:
        return float(s)
    except ValueError:
        return None


@st.cache_data(ttl=120, show_spinner=False)
def fetch_harem_gold():
    out = {}
    try:
        r = requests.get(
            "https://www.haremaltin.com/altin-fiyatlari",
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=6,
        )
        if r.status_code == 200:
            soup = BeautifulSoup(r.text, "html.parser")
            text = soup.get_text(" ", strip=True)
            patterns = {
                "GAUTRY": r"GRAM ALTIN\s+([\d.,]+)\s+([\d.,]+)",
                "CEYREK": r"ÇEYREK ALTIN\s+([\d.,]+)\s+([\d.,]+)",
                "YARIM": r"YARIM ALTIN\s+([\d.,]+)\s+([\d.,]+)",
                "TAM": r"TAM ALTIN\s+([\d.,]+)\s+([\d.,]+)",
            }
            for sym, pat in patterns.items():
                m = re.search(pat, text, flags=re.IGNORECASE)
                if m:
                    buy = _parse_tr_float(m.group(1))
                    sell = _parse_tr_float(m.group(2))
                    if buy and sell:
                        out[sym] = {"buy": buy, "sell": sell, "price": sell}
    except Exception:
        pass
    return out


@st.cache_data(ttl=90, show_spinner=False)
def fetch_quote(sym):
    info = ALL_CATALOG[sym]
    ticker = info["ticker"]

    if ticker.startswith("HAREM:"):
        harem = fetch_harem_gold()
        if sym in harem:
            d = harem[sym]
            return {"price": d["sell"], "buy": d["buy"], "sell": d["sell"], "chg_pct": 0.0, "wk_pct": 0.0}
        try:
            g = yf.Ticker("GC=F").history(period="5d")
            u = yf.Ticker("USDTRY=X").history(period="5d")
            if not g.empty and not u.empty:
                gram = float(g["Close"].iloc[-1]) * float(u["Close"].iloc[-1]) / 31.1035
                mult = {"GAUTRY": 1.0, "CEYREK": 1.63, "YARIM": 3.26, "TAM": 6.52}[sym]
                p = gram * mult
                return {"price": p, "buy": p * 0.992, "sell": p, "chg_pct": 0.0, "wk_pct": 0.0}
        except Exception:
            pass
        return {"price": 0.0, "buy": 0.0, "sell": 0.0, "chg_pct": 0.0, "wk_pct": 0.0}

    try:
        t = yf.Ticker(ticker)
        hist = t.history(period="10d", interval="1d")
        if hist is None or hist.empty:
            return {"price": 0.0, "chg_pct": 0.0, "wk_pct": 0.0}
        close = float(hist["Close"].iloc[-1])
        prev = float(hist["Close"].iloc[-2]) if len(hist) >= 2 else close
        wk_ref = float(hist["Close"].iloc[0]) if len(hist) >= 5 else prev
        chg = ((close - prev) / prev * 100.0) if prev else 0.0
        wk = ((close - wk_ref) / wk_ref * 100.0) if wk_ref else 0.0
        return {"price": close, "chg_pct": chg, "wk_pct": wk}
    except Exception:
        return {"price": 0.0, "chg_pct": 0.0, "wk_pct": 0.0}


@st.cache_data(ttl=180, show_spinner=False)
def fetch_candles(sym, tf):
    info = ALL_CATALOG[sym]
    ticker = info["ticker"]
    if ticker.startswith("HAREM:"):
        ticker = "GC=F"
    tf_map = {
        "1G": ("5d", "15m"),
        "1H": ("1mo", "1h"),
        "1A": ("3mo", "1d"),
        "6A": ("6mo", "1d"),
        "1Y": ("1y", "1d"),
    }
    period, interval = tf_map.get(tf, ("3mo", "1d"))
    try:
        df = yf.Ticker(ticker).history(period=period, interval=interval)
        return df if df is not None else pd.DataFrame()
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=600, show_spinner=False)
def fetch_fundamentals(sym):
    info = ALL_CATALOG[sym]
    out = {
        "pe": None,
        "pb": None,
        "high52": None,
        "low52": None,
        "target_mean": None,
        "target_high": None,
        "target_low": None,
    }
    ticker = info["ticker"]
    try:
        t = yf.Ticker(ticker)
        hist_1y = t.history(period="1y", interval="1d")
        if hist_1y is not None and not hist_1y.empty:
            out["high52"] = float(hist_1y["High"].max())
            out["low52"] = float(hist_1y["Low"].min())
        if info["group"] == "BIST 30":
            raw = t.info or {}
            out["pe"] = raw.get("trailingPE")
            out["pb"] = raw.get("priceToBook")
            out["target_mean"] = raw.get("targetMeanPrice")
            out["target_high"] = raw.get("targetHighPrice")
            out["target_low"] = raw.get("targetLowPrice")
    except Exception:
        pass
    return out


def calc_levels(df):
    if df is None or df.empty or len(df) < 10:
        return None
    closes = pd.Series(df["Close"]).astype(float)
    lows = df["Low"].values
    highs = df["High"].values
    close = float(closes.iloc[-1])

    ema20 = float(closes.ewm(span=min(20, len(closes)), adjust=False).mean().iloc[-1])
    ema50 = float(closes.ewm(span=min(50, len(closes)), adjust=False).mean().iloc[-1])
    slope_20 = (close - float(closes.iloc[-min(20, len(closes))])) / float(closes.iloc[-min(20, len(closes))])

    if close > ema20 and ema20 > ema50 and slope_20 > 0:
        trend = "Yükseliş"
    elif close < ema20 and slope_20 < 0:
        trend = "Düşüş"
    else:
        trend = "Yatay / Tepki"

    return {
        "support": float(np.min(lows[-min(20, len(lows)):])),
        "resistance": float(np.max(highs[-min(20, len(highs)):])),
        "major_support": float(np.min(lows)),
        "major_resistance": float(np.max(highs)),
        "trend": trend,
    }


def fmt_price(val, ccy="TRY"):
    if val is None or val == 0 or (isinstance(val, float) and np.isnan(val)):
        return "—"
    if ccy == "USD":
        return f"${val:,.2f}"
    if ccy == "PUAN":
        return f"{val:,.0f}"
    return f"{val:,.2f} ₺".replace(",", "X").replace(".", ",").replace("X", ".")


def tip_html(label, desc):
    return (
        f'<span class="tip-wrap"><span class="stat-k">{label}</span>'
        f'<span class="tip-icon">?</span>'
        f'<span class="tip-box">{desc}</span></span>'
    )


# ---------------------------------------------------------------------------
# FIFO PORTFÖY HESAPLAMA
# ---------------------------------------------------------------------------
def compute_portfolio_summary():
    state = st.session_state.state
    total_cost = 0.0
    total_val = 0.0
    total_realized = sum(state["realized_pnl"].values())
    rows = []

    all_syms = set(state["lots"].keys()) | set(state["realized_pnl"].keys())
    for sym in sorted(all_syms):
        if sym not in ALL_CATALOG:
            continue
        lots = state["lots"].get(sym, [])
        qty = int(sum(l["qty"] for l in lots))
        cost = sum(l["qty"] * l["price"] for l in lots)
        avg = (cost / qty) if qty > 0 else 0.0
        q = fetch_quote(sym)
        price = q["price"] or avg
        val = qty * price
        unrealized = val - cost
        realized = state["realized_pnl"].get(sym, 0.0)
        total_cost += cost
        total_val += val
        rows.append(
            {
                "sym": sym,
                "qty": qty,
                "avg": avg,
                "price": price,
                "unrealized": unrealized,
                "realized": realized,
                "chg_pct": q["chg_pct"],
                "wk_pct": q["wk_pct"],
            }
        )
    return total_val, total_val - total_cost, total_realized, rows


# ---------------------------------------------------------------------------
# DETAY EKRANI (THYAO / Midas modeli)
# ---------------------------------------------------------------------------
def render_detail(sym):
    state = st.session_state.state
    info = ALL_CATALOG[sym]
    q = fetch_quote(sym)
    is_fav = sym in state["favorites"]

    c_back, c_mid, c_fav = st.columns([1.3, 3.4, 1.4])
    with c_back:
        if st.button("← Geri", use_container_width=True):
            st.session_state.selected_sym = None
            st.rerun()
    with c_mid:
        st.markdown(
            f"<div class='detail-title-wrap'><div class='detail-sym'>{sym}</div>"
            f"<div class='detail-name'>{info['name']}</div></div>",
            unsafe_allow_html=True,
        )
    with c_fav:
        if st.button("★ Favori" if is_fav else "☆ Ekle", type="primary" if is_fav else "secondary", use_container_width=True):
            if is_fav:
                state["favorites"].remove(sym)
            else:
                state["favorites"].append(sym)
            save_state(state)
            st.rerun()

    cls = "pos" if q["chg_pct"] > 0 else ("neg" if q["chg_pct"] < 0 else "neu")
    st.markdown(
        f"<div style='margin:8px 0 6px 0;'>"
        f"<span style='font-size:1.6rem;font-weight:700;'>{fmt_price(q['price'], info['ccy'])}</span> "
        f"<span class='{cls}' style='font-size:0.95rem;'>{q['chg_pct']:+.2f}%</span>"
        f"</div>",
        unsafe_allow_html=True,
    )

    if "buy" in q and "sell" in q:
        st.caption(f"Harem Altın — Alış: {fmt_price(q['buy'], 'TRY')} | Satış: {fmt_price(q['sell'], 'TRY')}")

    tf = st.radio("Zaman Dilimi", ["1G", "1H", "1A", "6A", "1Y"], index=2, horizontal=True, label_visibility="collapsed")
    df = fetch_candles(sym, tf)
    if not df.empty:
        fig = go.Figure(
            data=[
                go.Candlestick(
                    x=df.index,
                    open=df["Open"],
                    high=df["High"],
                    low=df["Low"],
                    close=df["Close"],
                    increasing_line_color="#059669",
                    decreasing_line_color="#DC2626",
                )
            ]
        )
        fig.update_layout(
            margin=dict(l=0, r=0, t=6, b=0),
            height=250,
            xaxis_rangeslider_visible=False,
            plot_bgcolor="#FFFFFF",
            paper_bgcolor="#FFFFFF",
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("Bu zaman dilimi için grafik verisi alınamadı.")

    fund = fetch_fundamentals(sym)
    st.markdown("**Piyasa İstatistikleri**")
    st.markdown(
        f"""
        <div class="stat-grid">
            <div class="stat-box">
                {tip_html("52H Zirve", "Son 52 haftanın en yüksek fiyatı.")}
                <div class="stat-v">{fmt_price(fund.get("high52"), info["ccy"])}</div>
            </div>
            <div class="stat-box">
  
