import streamlit as st
import plotly.graph_objects as go
from engine import (
    ASSETS, load_state, save_state, get_quotes,
    fifo_summary, preview_fifo_sell, apply_fifo_sell
)

st.set_page_config(
    page_title="UGLUYATIRIM",
    page_icon="📈",
    layout="centered",
    initial_sidebar_state="collapsed"
)

MENUS = ["Favorilerim", "Endeksler", "BIST 100", "Varlıklar", "BIST 30", "Elimdekiler"]
if "menu" not in st.session_state:
    st.session_state.menu = "Favorilerim"

state = load_state()

@st.cache_data(ttl=30, show_spinner=False)
def cached_quotes():
    return get_quotes()

quotes = cached_quotes()
menu = st.session_state.menu

@st.dialog("Varlık Detayı & Mum Grafiği")
def asset_modal(sym: str):
    meta = ASSETS[sym]
    q = quotes[sym]
    st.markdown(f"### {sym} · {meta['name']}")
    st.caption(f"Kaynak: `{q['source']}` · {q['status']} · {q['updated_at']}")
    st.metric("Son Fiyat", f"{meta['unit']}{q['price']:,.2f}", f"%{q['day_pct']:+.2f}")
    tf = st.selectbox("Zaman Dilimi", ["1s", "4s", "1g", "1h"], key=f"dlg_tf_{sym}")
    base = q["price"]
    fig = go.Figure(data=[go.Candlestick(
        x=["T-4", "T-3", "T-2", "T-1", "Şimdi"],
        open=[base * 0.985, base * 0.992, base * 0.988, base * 0.996, base],
        high=[base * 1.012, base * 1.018, base * 1.011, base * 1.02, base * 1.006],
        low=[base * 0.975, base * 0.982, base * 0.978, base * 0.99, base * 0.994],
        close=[base * 0.992, base * 0.988, base * 0.996, base, base],
    )])
    fig.update_layout(height=240, margin=dict(l=6, r=6, t=14, b=6))
    st.plotly_chart(fig, use_container_width=True)

    target = st.number_input("Alarm Hedefi", value=float(round(base * 1.01, 2)), step=0.05, key=f"dlg_al_{sym}")
    if st.button("Alarm Kur", use_container_width=True):
        state["alarms"].append({
            "symbol": sym,
            "target": target,
            "direction": ">=",
            "active": True,
            "triggered": False
        })
        save_state(state)
        st.success("Alarm kaydedildi.")

st.markdown("""
<style>
  header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="collapsedControl"], #MainMenu, footer { display: none !important; }
  .block-container { padding: 8px 8px 72px 8px !important; max-width: 440px !important; }
  .num { font-variant-numeric: tabular-nums; }
  .pos { color: #15803d; font-weight: 700; }
  .neg { color: #dc2626; font-weight: 700; }
  /* Yatay kaydırmalı menü çubuğu */
  div[data-testid="stHorizontalBlock"]:has(button[key^="m_"]) {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    overflow-x: auto !important;
    gap: 6px !important;
    padding-bottom: 4px !important;
  }
  div[data-testid="stHorizontalBlock"]:has(button[key^="m_"]) > div {
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: fit-content !important;
  }
  /* Satır içi butonları tek satırda tut */
  div[data-testid="stHorizontalBlock"]:has(button[key^="c_"]) {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    gap: 4px !important;
  }
  div[data-testid="stHorizontalBlock"]:has(button[key^="c_"]) > div:first-child {
    flex: 1 1 auto !important;
    min-width: 0 !important;
  }
  div[data-testid="stHorizontalBlock"]:has(button[key^="c_"]) > div:not(:first-child) {
    flex: 0 0 42px !important;
    width: 42px !important;
  }
  div.stButton > button { border-radius: 10px; padding: 6px 8px; font-weight: 600; white-space: nowrap; }
  div.stButton > button[kind="primary"] { background: #f97316; border-color: #f97316; color: #fff; }
</style>
""", unsafe_allow_html=True)

realized_total = sum(x["pnl"] for x in state.get("realized_pnl", []))
unrealized_total = 0.0
for sym, lots in state.get("lots", {}).items():
    if lots and sym in quotes:
        unrealized_total += fifo_summary(lots, quotes[sym]["price"])["unrealized"]

st.markdown(
    f"<div class='num' style='margin-bottom:6px'>"
    f"<span style='font-size:19px;font-weight:700'>₺{realized_total + unrealized_total:,.2f}</span> "
    f"<span class='{'pos' if realized_total >= 0 else 'neg'}'>Gerçekleşen {realized_total:+,.2f}₺</span><br>"
    f"<span style='font-size:12px;color:#6b7280'>Açık K/Z: {unrealized_total:+,.2f}₺ · {menu}</span></div>",
    unsafe_allow_html=True
)

m_cols = st.columns(len(MENUS))
for idx, m in enumerate(MENUS):
    if m_cols[idx].button(m, key=f"m_{m}", type="primary" if menu == m else "secondary"):
        st.session_state.menu = m
        st.rerun()

def render_rows(symbols):
    if not symbols:
        st.info("Favorilerim şu an boş. Endeksler, BIST 100, BIST 30 veya Varlıklar sekmelerinden ☆ ile ekleyebilirsin.")
        return

    for sym in symbols:
        if sym not in ASSETS or sym not in quotes:
            continue
        meta = ASSETS[sym]
        q = quotes[sym]
        is_fav = sym in state["favorites"]
        cls = "pos" if q["day_pct"] >= 0 else "neg"
        c_info, c_fav, c_al, c_ch = st.columns([4, 1, 1, 1])
        c_info.markdown(
            f"<div class='num' style='line-height:1.25'><b>{sym}</b> <span style='font-size:11px;color:#6b7280'>({q['source']})</span><br>"
            f"<span style='font-size:13px;color:#374151'>{meta['unit']}{q['price']:,.2f}</span> "
            f"<span class='{cls}' style='font-size:12px'>%{q['day_pct']:+.2f}</span></div>",
            unsafe_allow_html=True
        )
        if c_fav.button("★" if is_fav else "☆", key=f"f_{sym}"):
            if is_fav:
                state["favorites"].remove(sym)
            else:
                state["favorites"].append(sym)
            save_state(state)
            st.rerun()
        if c_al.button("🔔", key=f"a_{sym}"):
            state["alarms"].append({
                "symbol": sym,
                "target": round(q["price"] * 1.01, 2),
                "direction": ">=",
                "active": True,
                "triggered": False
            })
            save_state(state)
            st.toast(f"{sym} alarmı eklendi")
        if c_ch.button("📈", key=f"c_{sym}"):
            asset_modal(sym)

if menu == "Favorilerim":
    render_rows(state["favorites"])
    if state["favorites"]:
        with st.expander("↕️ Favori Sıralamasını Düzenle"):
            order = st.multiselect("Sıra", list(ASSETS.keys()), default=[s for s in state["favorites"] if s in ASSETS])
            if st.button("Sırayı Kaydet", use_container_width=True):
                state["favorites"] = order
                save_state(state)
                st.rerun()
elif menu == "Endeksler":
    render_rows([k for k, v in ASSETS.items() if v["group"] == "INDEX"])
elif menu == "BIST 100":
    render_rows([k for k, v in ASSETS.items() if v["market"] == "bist"])
elif menu == "BIST 30":
    render_rows([k for k, v in ASSETS.items() if v["group"] == "BIST30"])
elif menu == "Varlıklar":
    render_rows([k for k, v in ASSETS.items() if v["group"] == "VARLIK"])
elif menu == "Elimdekiler":
    with st.form("trade_form"):
        sym = st.selectbox("Hisse", [k for k, v in ASSETS.items() if v["market"] == "bist"])
        side = st.radio("İşlem", ["Al", "Sat"], horizontal=True)
        qty = st.number_input("Lot", min_value=1.0, step=1.0, value=10.0)
        price = st.number_input("Fiyat", min_value=0.01, value=float(quotes[sym]["price"]))
        if st.form_submit_button("Kaydet", use_container_width=True):
            lots = state["lots"].setdefault(sym, [])
            if side == "Al":
                lots.append({"qty": qty, "price": price, "date": "2026-12-22"})
            else:
                new_lots, pnl = apply_fifo_sell(lots, qty, price)
                state["lots"][sym] = new_lots
                state["realized_pnl"].append({"symbol": sym, "pnl": pnl, "closed_at": "2026-12-22"})
            save_state(state)
            st.rerun()

    if st.button("Örnek / Eski Lotları Sıfırla", use_container_width=True):
        state["lots"] = {}
        state["realized_pnl"] = []
        save_state(state)
        st.rerun()

    for sym, lots in list(state["lots"].items()):
        if not lots or sym not in quotes:
            continue
        q = quotes[sym]
        s = fifo_summary(lots, q["price"])
        st.write(f"**{sym}** · {s['qty']:.0f} lot · Ort ₺{s['avg_cost']:.2f} · Açık K/Z: {s['unrealized']:+,.2f}₺")
        st.caption(f"FIFO Satış Önizleme (10 lot): {preview_fifo_sell(lots, min(10.0, s['qty']), q['price']):+,.2f}₺")
