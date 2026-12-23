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
    .brand-title { font-size: 1.2rem; font-weight: 700; color: #111827; }
    .market-pill { font-size: 0.68rem; font-weight: 600; padding: 3px 8px; border-radius: 999px; white-space: nowrap; }
    .pill-open { background: #ECFDF5; color: #059669; }
    .pill-closed { background: #F3F4F6; color: #6B7280; }
    .detail-title-wrap { text-align: center; flex: 1; min-width: 0; }
    .detail-sym { font-size: 1rem; font-weight: 700; color: #111827; line-height: 1.1; }
    .detail-name { font-size: 0.72rem; color: #6B7280; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .pnl-card { background: #F9FAFB; border: 1px solid #E5E7EB; border-radius: 14px; padding: 12px 14px; margin-bottom: 10px; }
    .pnl-label { font-size: 0.74rem; color: #6B7280; font-weight: 500; }
    .pnl-value { font-size: 1.3rem; font-weight: 700; color: #111827; }
    .pos { color: #059669 !important; font-weight: 600; }
    .neg { color: #DC2626 !important; font-weight: 600; }
    .neu { color: #6B7280 !important; font-weight: 600; }
    .asset-row { display: flex; justify-content: space-between; align-items: center; padding: 9px 2px; border-bottom: 1px solid #F3F4F6; }
    .asset-sym { font-size: 0.94rem; font-weight: 700; color: #111827; line-height: 1.15; }
    .asset-name { font-size: 0.72rem; color: #6B7280; }
    .asset-price { font-size: 0.94rem; font-weight: 700; color: #111827; text-align: right; }
    .asset-chg { font-size: 0.74rem; font-weight: 600; text-align: right; }
    .stat-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin: 6px 0 10px 0; }
    .stat-box { background: #F9FAFB; border: 1px solid #E5E7EB; border-radius: 10px; padding: 8px 10px; }
    .stat-k { font-size: 0.72rem; color: #6B7280; font-weight: 600; }
    .stat-v { font-size: 0.95rem; font-weight: 700; color: #111827; margin-top: 2px; }
    .ta-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 8px; }
    .ta-cell { border: 1px solid #E5E7EB; border-radius: 10px; padding: 8px 10px; background: #FFFFFF; }
    .ta-lbl { font-size: 0.7rem; color: #6B7280; }
    .ta-val { font-size: 0.92rem; font-weight: 700; color: #111827; margin-top: 2px; }
    .tip-wrap { position: relative; display: inline-flex; align-items: center; gap: 4px; cursor: help; }
    .tip-icon { display: inline-flex; justify-content: center; align-items: center; width: 14px; height: 14px; font-size: 9px; border-radius: 50%; border: 1px solid #9CA3AF; color: #6B7280; font-weight: 700; }
    .tip-box { visibility: hidden; opacity: 0; position: absolute; bottom: 135%; left: 0; width: 210px; background: #111827; color: #FFFFFF; font-size: 0.69rem; line-height: 1.35; padding: 7px 9px; border-radius: 8px; z-index: 999; pointer-events: none; }
    .tip-wrap:active .tip-box, .tip-wrap:hover .tip-box { visibility: visible; opacity: 1; }
    div.stButton > button[kind="primary"] { background-color: #F97316 !important; border-color: #F97316 !important; color: #FFFFFF !important; border-radius: 10px !important; font-weight: 600 !important; }
    div.stButton > button { border-radius: 10px !important; font-size: 0.78rem !important; padding: 0.32rem 0.55rem !important; white-space: nowrap !important; }
    </style>
    """,
    unsafe_allow_html=True,
)

BIST30 = {
    "AKBNK": ("Akbank", "AKBNK.IS"), "ASELS": ("Aselsan", "ASELS.IS"), "BIMAS": ("BİM Mağazalar", "BIMAS.IS"),
    "DOHOL": ("Doğan Holding", "DOHOL.IS"), "EKGYO": ("Emlak Konut GYO", "EKGYO.IS"), "EREGL": ("Ereğli Demir Çelik", "EREGL.IS"),
    "FROTO": ("Ford Otosan", "FROTO.IS"), "GARAN": ("Garanti BBVA", "GARAN.IS"), "HEKTS": ("Hektaş", "HEKTS.IS"),
    "ISCTR": ("İş Bankası (C)", "ISCTR.IS"), "KCHOL": ("Koç Holding", "KCHOL.IS"), "KOZAL": ("Koza Altın", "KOZAL.IS"),
    "KRDMD": ("Kardemir (D)", "KRDMD.IS"), "MGROS": ("Migros", "MGROS.IS"), "ODAS": ("Odaş Elektrik", "ODAS.IS"),
    "OYAKC": ("Oyak Çimento", "OYAKC.IS"), "PETKM": ("Petkim", "PETKM.IS"), "PGSUS": ("Pegasus", "PGSUS.IS"),
    "SAHOL": ("Sabancı Holding", "SAHOL.IS"), "SASA": ("Sasa Polyester", "SASA.IS"), "SISE": ("Şişecam", "SISE.IS"),
    "TCELL": ("Turkcell", "TCELL.IS"), "THYAO": ("Türk Hava Yolları", "THYAO.IS"), "TOASO": ("Tofaş Oto", "TOASO.IS"),
    "TUPRS": ("Tüpraş", "TUPRS.IS"), "YKBNK": ("Yapı Kredi", "YKBNK.IS"),
}
INDICES = {"XU100": ("BIST 100", "XU100.IS"), "XU030": ("BIST 30", "XU030.IS"), "XBANK": ("BIST Banka", "XBANK.IS"), "XUSIN": ("BIST Sınai", "XUSIN.IS")}
ASSETS = {
    "BTC": ("Bitcoin", "BTC-USD", "USD"), "ETH": ("Ethereum", "ETH-USD", "USD"),
    "USDTRY": ("Dolar / TL", "USDTRY=X", "TRY"), "EURTRY": ("Euro / TL", "EURTRY=X", "TRY"),
    "XAUUSD": ("Ons Altın", "GC=F", "USD"), "GAUTRY": ("Gram Altın", "HAREM:GRAM", "TRY"),
    "CEYREK": ("Çeyrek Altın", "HAREM:CEYREK", "TRY"), "YARIM": ("Yarım Altın", "HAREM:YARIM", "TRY"),
    "TAM": ("Tam Altın", "HAREM:TAM", "TRY"),
}

ALL_CATALOG = {}
for k, (n, t) in BIST30.items():
    ALL_CATALOG[k] = {"name": n, "ticker": t, "group": "BIST 30", "ccy": "TRY"}
for k, (n, t) in INDICES.items():
    ALL_CATALOG[k] = {"name": n, "ticker": t, "group": "Endeks", "ccy": "PUAN"}
for k, (n, t, c) in ASSETS.items():
    ALL_CATALOG[k] = {"name": n, "ticker": t, "group": "Varlık", "ccy": c}


def default_state():
    return {"favorites": [], "lots": {}, "realized_pnl": {}, "alerts": []}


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
    return now.weekday() < 5 and datetime.time(9, 0) <= now.time() <= datetime.time(19, 0)


def _parse_tr_float(val):
    if val is None:
        return None
    s = re.sub(r"[^0-9.\-]", "", str(val).strip().replace(".", "").replace(",", "."))
    try:
        return float(s)
    except ValueError:
        return None


@st.cache_data(ttl=120, show_spinner=False)
def fetch_harem_gold():
    out = {}
    try:
        r = requests.get("https://www.haremaltin.com/altin-fiyatlari", headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
        if r.status_code == 200:
            text = BeautifulSoup(r.text, "html.parser").get_text(" ", strip=True)
            patterns = {
                "GAUTRY": r"GRAM ALTIN\s+([\d.,]+)\s+([\d.,]+)",
                "CEYREK": r"ÇEYREK ALTIN\s+([\d.,]+)\s+([\d.,]+)",
                "YARIM": r"YARIM ALTIN\s+([\d.,]+)\s+([\d.,]+)",
                "TAM": r"TAM ALTIN\s+([\d.,]+)\s+([\d.,]+)",
            }
            for sym, pat in patterns.items():
                m = re.search(pat, text, flags=re.IGNORECASE)
                if m:
                    buy, sell = _parse_tr_float(m.group(1)), _parse_tr_float(m.group(2))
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
                p = gram * {"GAUTRY": 1.0, "CEYREK": 1.63, "YARIM": 3.26, "TAM": 6.52}[sym]
                return {"price": p, "buy": p * 0.992, "sell": p, "chg_pct": 0.0, "wk_pct": 0.0}
        except Exception:
            pass
        return {"price": 0.0, "buy": 0.0, "sell": 0.0, "chg_pct": 0.0, "wk_pct": 0.0}
    try:
        hist = yf.Ticker(ticker).history(period="10d", interval="1d")
        if hist is None or hist.empty:
            return {"price": 0.0, "chg_pct": 0.0, "wk_pct": 0.0}
        close = float(hist["Close"].iloc[-1])
        prev = float(hist["Close"].iloc[-2]) if len(hist) >= 2 else close
        wk_ref = float(hist["Close"].iloc[0]) if len(hist) >= 5 else prev
        return {
            "price": close,
            "chg_pct": ((close - prev) / prev * 100.0) if prev else 0.0,
            "wk_pct": ((close - wk_ref) / wk_ref * 100.0) if wk_ref else 0.0,
        }
    except Exception:
        return {"price": 0.0, "chg_pct": 0.0, "wk_pct": 0.0}


@st.cache_data(ttl=180, show_spinner=False)
def fetch_candles(sym, tf):
    ticker = ALL_CATALOG[sym]["ticker"]
    if ticker.startswith("HAREM:"):
        ticker = "GC=F"
    period, interval = {"1G": ("5d", "15m"), "1H": ("1mo", "1h"), "1A": ("3mo", "1d"), "6A": ("6mo", "1d"), "1Y": ("1y", "1d")}.get(tf, ("3mo", "1d"))
    try:
        df = yf.Ticker(ticker).history(period=period, interval=interval)
        return df if df is not None else pd.DataFrame()
    except Exception:
        return pd.DataFrame()


@st.cache_data(ttl=600, show_spinner=False)
def fetch_fundamentals(sym):
    info = ALL_CATALOG[sym]
    out = {"pe": None, "pb": None, "high52": None, "low52": None, "target_mean": None, "target_high": None, "target_low": None}
    try:
        t = yf.Ticker(info["ticker"])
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
    lows, highs = df["Low"].values, df["High"].values
    close = float(closes.iloc[-1])
    ema20 = float(closes.ewm(span=min(20, len(closes)), adjust=False).mean().iloc[-1])
    ema50 = float(closes.ewm(span=min(50, len(closes)), adjust=False).mean().iloc[-1])
    slope_20 = (close - float(closes.iloc[-min(20, len(closes))])) / float(closes.iloc[-min(20, len(closes))])
    trend = "Yükseliş" if (close > ema20 and ema20 > ema50 and slope_20 > 0) else ("Düşüş" if (close < ema20 and slope_20 < 0) else "Yatay / Tepki")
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
    return f'<span class="tip-wrap"><span class="stat-k">{label}</span><span class="tip-icon">?</span><span class="tip-box">{desc}</span></span>'


def compute_portfolio_summary():
    state = st.session_state.state
    total_cost = total_val = 0.0
    total_realized = sum(state["realized_pnl"].values())
    rows = []
    for sym in sorted(set(state["lots"].keys()) | set(state["realized_pnl"].keys())):
        if sym not in ALL_CATALOG:
            continue
        lots = state["lots"].get(sym, [])
        qty = int(sum(l["qty"] for l in lots))
        cost = sum(l["qty"] * l["price"] for l in lots)
        avg = (cost / qty) if qty > 0 else 0.0
        q = fetch_quote(sym)
        price = q["price"] or avg
        val = qty * price
        total_cost += cost
        total_val += val
        rows.append({"sym": sym, "qty": qty, "avg": avg, "price": price, "unrealized": val - cost, "realized": state["realized_pnl"].get(sym, 0.0), "chg_pct": q["chg_pct"], "wk_pct": q["wk_pct"]})
    return total_val, total_val - total_cost, total_realized, rows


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
        st.markdown(f'<div class="detail-title-wrap"><div class="detail-sym">{sym}</div><div class="detail-name">{info["name"]}</div></div>', unsafe_allow_html=True)
    with c_fav:
        if st.button("★ Favori" if is_fav else "☆ Ekle", type="primary" if is_fav else "secondary", use_container_width=True):
            state["favorites"].remove(sym) if is_fav else state["favorites"].append(sym)
            save_state(state)
            st.rerun()

    cls = "pos" if q["chg_pct"] > 0 else ("neg" if q["chg_pct"] < 0 else "neu")
    st.markdown(f'<div style="margin:8px 0 6px 0;"><span style="font-size:1.6rem;font-weight:700;">{fmt_price(q["price"], info["ccy"])}</span> <span class="{cls}" style="font-size:0.95rem;">{q["chg_pct"]:+.2f}%</span></div>', unsafe_allow_html=True)

    if "buy" in q and "sell" in q:
        st.caption(f"Harem Altın — Alış: {fmt_price(q['buy'], 'TRY')} | Satış: {fmt_price(q['sell'], 'TRY')}")

    tf = st.radio("Zaman Dilimi", ["1G", "1H", "1A", "6A", "1Y"], index=2, horizontal=True, label_visibility="collapsed")
    df = fetch_candles(sym, tf)
    if not df.empty:
        fig = go.Figure(data=[go.Candlestick(x=df.index, open=df["Open"], high=df["High"], low=df["Low"], close=df["Close"], increasing_line_color="#059669", decreasing_line_color="#DC2626")])
        fig.update_layout(margin=dict(l=0, r=0, t=6, b=0), height=250, xaxis_rangeslider_visible=False, plot_bgcolor="#FFFFFF", paper_bgcolor="#FFFFFF")
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("Bu zaman dilimi için grafik verisi alınamadı.")

    fund = fetch_fundamentals(sym)
    st.markdown("**Piyasa İstatistikleri**")
    st.markdown(
        f'<div class="stat-grid">'
        f'<div class="stat-box">{tip_html("52H Zirve", "Son 52 haftanın en yüksek fiyatı.")}<div class="stat-v">{fmt_price(fund.get("high52"), info["ccy"])}</div></div>'
        f'<div class="stat-box">{tip_html("52H Dip", "Son 52 haftanın en düşük fiyatı.")}<div class="stat-v">{fmt_price(fund.get("low52"), info["ccy"])}</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    st.markdown("**Temel Çarpanlar**")
    pe = f"{fund['pe']:.2f}" if isinstance(fund.get("pe"), (int, float)) else "—"
    pb = f"{fund['pb']:.2f}" if isinstance(fund.get("pb"), (int, float)) else "—"
    st.markdown(
        f'<div class="stat-grid">'
        f'<div class="stat-box">{tip_html("F/K", "Fiyat / Kazanç oranı.")}<div class="stat-v">{pe}</div></div>'
        f'<div class="stat-box">{tip_html("PD/DD", "Piyasa Değeri / Defter Değeri.")}<div class="stat-v">{pb}</div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    levels = calc_levels(df)
    with st.expander("Teknik Analiz Özeti", expanded=True):
        if levels:
            t_cls = "pos" if levels["trend"] == "Yükseliş" else ("neg" if levels["trend"] == "Düşüş" else "neu")
            st.markdown(f'Trend Durumu: <span class="{t_cls}">{levels["trend"]}</span>', unsafe_allow_html=True)
            st.markdown(
                f'<div class="ta-grid">'
                f'<div class="ta-cell"><div class="ta-lbl">Destek (20 bar)</div><div class="ta-val">{fmt_price(levels["support"], info["ccy"])}</div></div>'
                f'<div class="ta-cell"><div class="ta-lbl">Direnç (20 bar)</div><div class="ta-val">{fmt_price(levels["resistance"], info["ccy"])}</div></div>'
                f'<div class="ta-cell"><div class="ta-lbl">Ana Destek</div><div class="ta-val">{fmt_price(levels["major_support"], info["ccy"])}</div></div>'
                f'<div class="ta-cell"><div class="ta-lbl">Ana Direnç</div><div class="ta-val">{fmt_price(levels["major_resistance"], info["ccy"])}</div></div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.caption("Teknik seviye için yeterli mum verisi bulunamadı.")

        cur_price_str = fmt_price(q["price"], info["ccy"])
        st.markdown(
            f'<div style="margin-top:10px;font-size:0.82rem;font-weight:600;">12 Ay Hedef Fiyat <span style="color:#6B7280;font-weight:400;">• Güncel: {cur_price_str}</span></div>',
            unsafe_allow_html=True,
        )
        if isinstance(fund.get("target_mean"), (int, float)):
            st.markdown(
                f'<div class="ta-grid">'
                f'<div class="ta-cell"><div class="ta-lbl">Düşük</div><div class="ta-val">{fmt_price(fund.get("target_low"), info["ccy"])}</div></div>'
                f'<div class="ta-cell"><div class="ta-lbl">Ortalama</div><div class="ta-val">{fmt_price(fund.get("target_mean"), info["ccy"])}</div></div>'
                f'<div class="ta-cell" style="grid-column:span 2;"><div class="ta-lbl">Yüksek</div><div class="ta-val">{fmt_price(fund.get("target_high"), info["ccy"])}</div></div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.caption("Bu sembol için aracı kurum 12 aylık hedef fiyat verisi sağlayıcıda yok.")

    with st.expander("Fiyat / Yakınlık Alarmı Kur"):
        with st.form(f"alert_{sym}"):
            target = st.number_input("Hedef Fiyat", min_value=0.0, value=float(round(q["price"] * 1.03, 2)) if q["price"] else 100.0, step=0.1)
            pct = st.number_input("Yakınlık Payı (%)", min_value=0.1, max_value=10.0, value=1.0, step=0.1)
            if st.form_subm
