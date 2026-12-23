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
DATA_FILE = "portfolio_state.json"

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
        padding: 0.75rem 0.9rem 2.5rem 0.9rem;
    }
    /* Üst bar ve portföy özet kartı */
    .top-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 4px 0 8px 0;
    }
    .brand-title {
        font-size: 1.25rem;
        font-weight: 700;
        letter-spacing: -0.02em;
        color: #111827;
    }
    .market-pill {
        font-size: 0.7rem;
        font-weight: 600;
        padding: 3px 8px;
        border-radius: 999px;
    }
    .pill-open { background: #ECFDF5; color: #059669; }
    .pill-closed { background: #F3F4F6; color: #6B7280; }

    .pnl-card {
        background: #F9FAFB;
        border: 1px solid #E5E7EB;
        border-radius: 14px;
        padding: 12px 14px;
        margin-bottom: 10px;
    }
    .pnl-label { font-size: 0.75rem; color: #6B7280; font-weight: 500; }
    .pnl-value { font-size: 1.35rem; font-weight: 700; color: #111827; }
    .pos { color: #059669 !important; font-weight: 600; }
    .neg { color: #DC2626 !important; font-weight: 600; }
    .neu { color: #6B7280 !important; font-weight: 600; }

    /* Kompakt varlık satırı (ekranda 5-6 varlık) */
    .asset-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        padding: 9px 2px;
        border-bottom: 1px solid #F3F4F6;
    }
    .asset-sym { font-size: 0.95rem; font-weight: 700; color: #111827; line-height: 1.15; }
    .asset-name { font-size: 0.72rem; color: #6B7280; }
    .asset-price { font-size: 0.95rem; font-weight: 700; color: #111827; text-align: right; }
    .asset-chg { font-size: 0.75rem; font-weight: 600; text-align: right; }

    /* Basılı tutunca açılan bilgi ipucu (tooltip) */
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
        width: 15px;
        height: 15px;
        font-size: 10px;
        border-radius: 50%;
        border: 1px solid #9CA3AF;
        color: #6B7280;
        font-weight: 700;
    }
    .tip-box {
        visibility: hidden;
        opacity: 0;
        position: absolute;
        bottom: 130%;
        left: 0;
        width: 210px;
        background: #111827;
        color: #FFFFFF;
        font-size: 0.7rem;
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

    /* Turuncu favori / aksiyon vurgusu */
    div.stButton > button[kind="primary"] {
        background-color: #F97316 !important;
        border-color: #F97316 !important;
        color: #FFFFFF !important;
        border-radius: 10px !important;
        font-weight: 600 !important;
    }
    div.stButton > button {
        border-radius: 10px !important;
        font-size: 0.8rem !important;
        padding: 0.35rem 0.6rem !important;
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
        "lots": {},        # {"THYAO": [{"qty": 10, "price": 295.0, "date": "2026-12-23"}]}
        "realized_pnl": {},  # {"THYAO": 0.0}
        "alerts": [],      # [{"sym": "THYAO", "target": 320.0, "pct": 1.0, "active": True}]
    }


def load_state():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            for k, v in default_state().items():
                data.setdefault(k, v)
            return data
        except Exception:
            pass
    return default_state()


def save_state(state):
    try:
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
        # Yedek: Ons * USDTRY / 31.1035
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
    if info["group"] != "BIST 30":
        return {}
    try:
        raw = yf.Ticker(info["ticker"]).info or {}
        return {
            "pe": raw.get("trailingPE"),
            "pb": raw.get("priceToBook"),
            "mcap": raw.get("marketCap"),
            "high52": raw.get("fiftyTwoWeekHigh"),
            "low52": raw.get("fiftyTwoWeekLow"),
            "target_mean": raw.get("targetMeanPrice"),
            "target_high": raw.get("targetHighPrice"),
            "target_low": raw.get("targetLowPrice"),
        }
    except Exception:
        return {}


def calc_levels(df):
    if df is None or df.empty or len(df) < 10:
        return None
    lows = df["Low"].values
    highs = df["High"].values
    close = float(df["Close"].iloc[-1])
    recent_low = float(np.min(lows[-20:]))
    recent_high = float(np.max(highs[-20:]))
    major_low = float(np.min(lows))
    major_high = float(np.max(highs))
    sma20 = float(pd.Series(df["Close"]).rolling(min(20, len(df))).mean().iloc[-1])
    trend = "Yükseliş" if close >= sma20 else "Düşüş / Yatay"
    return {
        "support": recent_low,
        "resistance": recent_high,
        "major_support": major_low,
        "major_resistance": major_high,
        "trend": trend,
    }


def fmt_price(val, ccy="TRY"):
    if val is None or val == 0:
        return "—"
    if ccy == "USD":
        return f"${val:,.2f}"
    if ccy == "PUAN":
        return f"{val:,.0f}"
    return f"{val:,.2f} ₺".replace(",", "X").replace(".", ",").replace("X", ".")


def tip_html(label, desc):
    return (
        f'<span class="tip-wrap"><strong>{label}</strong>'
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

    c1, c2, c3 = st.columns([1.2, 4, 1.3])
    with c1:
        if st.button("← Geri", use_container_width=True):
            st.session_state.selected_sym = None
            st.rerun()
    with c2:
        st.markdown(f"<div style='text-align:center'><b>{sym}</b><br><span style='font-size:0.75rem;color:#6B7280'>{info['name']}</span></div>", unsafe_allow_html=True)
    with c3:
        is_fav = sym in state["favorites"]
        if st.button("★ Favori" if is_fav else "☆ Ekle", type="primary" if is_fav else "secondary", use_container_width=True):
            if is_fav:
                state["favorites"].remove(sym)
            else:
                state["favorites"].append(sym)
            save_state(state)
            st.rerun()

    cls = "pos" if q["chg_pct"] > 0 else ("neg" if q["chg_pct"] < 0 else "neu")
    st.markdown(
        f"<div style='margin:6px 0 8px 0;'>"
        f"<span style='font-size:1.65rem;font-weight:700;'>{fmt_price(q['price'], info['ccy'])}</span> "
        f"<span class='{cls}' style='font-size:0.95rem;'>{q['chg_pct']:+.2f}%</span>"
        f"</div>",
        unsafe_allow_html=True,
    )

    if "buy" in q and "sell" in q:
        st.caption(f"Harem Altın — Alış: {fmt_price(q['buy'], 'TRY')} | Satış: {fmt_price(q['sell'], 'TRY')}")

    # Tek Mum Grafik + Zaman Dilimi Seçici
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
            margin=dict(l=0, r=0, t=8, b=0),
            height=260,
            xaxis_rangeslider_visible=False,
            plot_bgcolor="#FFFFFF",
            paper_bgcolor="#FFFFFF",
        )
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("Bu zaman dilimi için grafik verisi alınamadı.")

    # Genel Piyasa İstatistikleri (Üstte)
    fund = fetch_fundamentals(sym)
    st.markdown("#### Piyasa İstatistikleri")
    m1, m2 = st.columns(2)
    with m1:
        st.markdown(f"{tip_html('52H Zirve', 'Son 52 haftanın en yüksek fiyatı.')}: {fmt_price(fund.get('high52'), info['ccy'])}", unsafe_allow_html=True)
    with m2:
        st.markdown(f"{tip_html('52H Dip', 'Son 52 haftanın en düşük fiyatı.')}: {fmt_price(fund.get('low52'), info['ccy'])}", unsafe_allow_html=True)

    # Temel Çarpanlar (Altta: F/K, PD/DD)
    st.markdown("#### Temel Çarpanlar")
    f1, f2 = st.columns(2)
    pe = f"{fund['pe']:.2f}" if fund.get("pe") else "—"
    pb = f"{fund['pb']:.2f}" if fund.get("pb") else "—"
    with f1:
        st.markdown(f"{tip_html('F/K', 'Fiyat / Kazanç oranı. Şirketin yıllık kârının kaç katından işlem gördüğünü gösterir.')}: **{pe}**", unsafe_allow_html=True)
    with f2:
        st.markdown(f"{tip_html('PD/DD', 'Piyasa Değeri / Defter Değeri. Şirketin özkaynaklarına göre fiyatlamasını gösterir.')}: **{pb}**", unsafe_allow_html=True)

    # Açılır Teknik Analiz Özeti (Destek, Direnç, Ana Destek/Direnç, 12 Ay Hedef Fiyat)
    levels = calc_levels(df)
    with st.expander("Teknik Analiz Özeti"):
        if levels:
            st.markdown(f"**Trend Durumu:** {levels['trend']}")
            l1, l2 = st.columns(2)
            l1.metric("Destek", fmt_price(levels["support"], info["ccy"]))
            l2.metric("Direnç", fmt_price(levels["resistance"], info["ccy"]))
            l3, l4 = st.columns(2)
            l3.metric("Ana Destek", fmt_price(levels["major_support"], info["ccy"]))
            l4.metric("Ana Direnç", fmt_price(levels["major_resistance"], info["ccy"]))

        if fund.get("target_mean"):
            st.markdown("---")
            st.markdown(
                f"**12 Ay Hedef Fiyat** &nbsp;|&nbsp; Güncel: **{fmt_price(q['price'], info['ccy'])}**",
                unsafe_allow_html=True,
            )
            t1, t2, t3 = st.columns(3)
            t1.metric("Düşük", fmt_price(fund.get("target_low"), info["ccy"]))
            t2.metric("Ortalama", fmt_price(fund.get("target_mean"), info["ccy"]))
            t3.metric("Yüksek", fmt_price(fund.get("target_high"), info["ccy"]))

    # Alarm Ekleme (Yakınlık Alarmı)
    with st.expander("Fiyat / Yakınlık Alarmı Kur"):
        with st.form(f"alert_{sym}"):
            target = st.number_input("Hedef Fiyat", min_value=0.0, value=float(round(q["price"] * 1.03, 2)) if q["price"] else 100.0, step=0.1)
            pct = st.number_input("Yakınlık Payı (%)", min_value=0.1, max_value=10.0, value=1.0, step=0.1)
            if st.form_submit_button("Alarmı Kaydet", use_container_width=True):
                state["alerts"].append({"sym": sym, "target": target, "pct": pct, "active": True})
                save_state(state)
                st.success(f"{sym} için {target:.2f} (±%{pct}) alarmı kaydedildi.")


# ---------------------------------------------------------------------------
# LİSTE SATIRI BİLEŞENİ (Kompakt)
# ---------------------------------------------------------------------------
def render_asset_list(symbols, key_prefix):
    if not symbols:
        st.info("Bu listede henüz varlık yok.")
        return
    for sym in symbols:
        info = ALL_CATALOG[sym]
        q = fetch_quote(sym)
        cls = "pos" if q["chg_pct"] > 0 else ("neg" if q["chg_pct"] < 0 else "neu")
        c1, c2 = st.columns([4.2, 1.1])
        with c1:
            st.markdown(
                f"""
                <div class="asset-row">
                    <div>
                        <div class="asset-sym">{sym}</div>
                        <div class="asset-name">{info['name']}</div>
                    </div>
                    <div>
                        <div class="asset-price">{fmt_price(q['price'], info['ccy'])}</div>
                        <div class="asset-chg {cls}">{q['chg_pct']:+.2f}%</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with c2:
            st.write("")
            if st.button("Aç", key=f"{key_prefix}_{sym}", use_container_width=True):
                st.session_state.selected_sym = sym
                st.rerun()


# ---------------------------------------------------------------------------
# ANA EKRAN
# ---------------------------------------------------------------------------
if st.session_state.selected_sym:
    render_detail(st.session_state.selected_sym)
    st.stop()

open_now = is_market_open()
pill_cls = "pill-open" if open_now else "pill-closed"
pill_txt = "Piyasa Açık" if open_now else "Piyasa Kapalı • Son Fiyat"

h1, h2 = st.columns([4.2, 0.9])
with h1:
    st.markdown(
        f"<div class='top-header'><span class='brand-title'>Ulu Yatırım</span>"
        f"<span class='market-pill {pill_cls}'>{pill_txt}</span></div>",
        unsafe_allow_html=True,
    )
with h2:
    if st.button("🔍", use_container_width=True):
        st.session_state.show_search = not st.session_state.show_search

if st.session_state.show_search:
    q_txt = st.text_input("Sembol veya şirket ara...", placeholder="Örn: THYAO, BTC, Gram").strip().upper()
    if q_txt:
        matches = [
            s for s, meta in ALL_CATALOG.items()
            if q_txt in s or q_txt in meta["name"].upper()
        ]
        render_asset_list(matches[:8], "search")

# Portföy Özet Kartı (Üstte)
total_val, total_unrl, total_rl, pf_rows = compute_portfolio_summary()
pnl_cls = "pos" if total_unrl > 0 else ("neg" if total_unrl < 0 else "neu")
st.markdown(
    f"""
    <div class="pnl-card">
        <div class="pnl-label">Toplam Portföy Değeri &nbsp;|&nbsp; Gerçekleşmiş K/Z: {fmt_price(total_rl, 'TRY')}</div>
        <div class="pnl-value">{fmt_price(total_val, 'TRY')}
            <span class="{pnl_cls}" style="font-size:0.9rem;margin-left:6px;">{total_unrl:+,.2f} ₺</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Sekmeler
tab_fav, tab_b30, tab_idx, tab_ast, tab_pf = st.tabs(
    ["Favorilerim", "BIST 30", "Endeksler", "Varlıklar", "Elimdekiler"]
)

with tab_fav:
    favs = st.session_state.state["favorites"]
    if not favs:
        st.info("Favorilerim ekranı boş. Üstteki arama butonundan veya diğer sekmelerden varlık açıp turuncu **Ekle** butonuna basabilirsin.")
    else:
        render_asset_list(favs, "fav")

with tab_b30:
    render_asset_list(list(BIST30.keys()), "b30")

with tab_idx:
    render_asset_list(list(INDICES.keys()), "idx")

with tab_ast:
    render_asset_list(list(ASSETS.keys()), "ast")

with tab_pf:
    state = st.session_state.state
    with st.expander("Alım / Satım İşlemi Ekle (FIFO)"):
        with st.form("trade_form"):
            side = st.radio("İşlem", ["Alış", "Satış"], horizontal=True)
            t_sym = st.selectbox("Varlık", list(BIST30.keys()) + list(ASSETS.keys()))
            t_qty = st.number_input("Adet (Tam Sayı)", min_value=1, value=1, step=1)
            t_price = st.number_input("Birim Fiyat", min_value=0.01, value=100.0, step=0.1)
            if st.form_submit_button("İşlemi Kaydet", type="primary", use_container_width=True):
                lots = state["lots"].setdefault(t_sym, [])
                if side == "Alış":
                    lots.append({"qty": int(t_qty), "price": float(t_price), "date": datetime.date.today().isoformat()})
                    st.success(f"{t_sym}: {int(t_qty)} adet alış eklendi.")
                else:
                    rem = int(t_qty)
                    realized = 0.0
                    new_lots = []
                    for lot in lots:
                        if rem <= 0:
                            new_lots.append(lot)
                            continue
                        take = min(rem, lot["qty"])
                        realized += take * (float(t_price) - lot["price"])
                        if lot["qty"] - take > 0:
                            new_lots.append({"qty": lot["qty"] - take, "price": lot["price"], "date": lot["date"]})
                        rem -= take
                    state["lots"][t_sym] = new_lots
                    state["realized_pnl"][t_sym] = state["realized_pnl"].get(t_sym, 0.0) + realized
                    st.success(f"{t_sym}: Satış işlendi. Gerçekleşen K/Z: {realized:+,.2f} ₺")
                save_state(state)
                st.rerun()

    if not pf_rows:
        st.info("Henüz kayıtlı pozisyonun yok.")
    else:
        for r in pf_rows:
            u_cls = "pos" if r["unrealized"] > 0 else ("neg" if r["unrealized"] < 0 else "neu")
            st.markdown(
                f"""
                <div class="asset-row">
                    <div>
                        <div class="asset-sym">{r['sym']} <span style="font-size:0.72rem;color:#6B7280;font-weight:500;">({r['qty']} adet • Ort: {r['avg']:.2f})</span></div>
                        <div class="asset-name">Günlük: {r['chg_pct']:+.2f}% • Haftalık: {r['wk_pct']:+.2f}% • Gerç. K/Z: {r['realized']:+,.2f} ₺</div>
                    </div>
                    <div>
                        <div class="asset-price">{fmt_price(r['price'], ALL_CATALOG[r['sym']]['ccy'])}</div>
                        <div class="asset-chg {u_cls}">{r['unrealized']:+,.2f} ₺</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
