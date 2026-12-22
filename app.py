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

MENUS = ["Favorilerim", "Endeksler", "BIST 100", "BIST 30", "Varlıklar", "Elimdekiler"]
if "menu" not in st.session_state:
    st.session_state.menu = "Favorilerim"
if "selected_asset" not in st.session_state:
    st.session_state.selected_asset = None

state = load_state()
menu = st.session_state.menu

def symbols_for_menu(m: str) -> list[str]:
    if m == "Favorilerim":
        return [s for s in state["favorites"] if s in ASSETS]
    if m == "Endeksler":
        return [k for k, v in ASSETS.items() if "INDEX" in v["lists"]]
    if m == "BIST 100":
        return [k for k, v in ASSETS.items() if "BIST100" in v["lists"]]
    if m == "BIST 30":
        return [k for k, v in ASSETS.items() if "BIST30" in v["lists"]]
    if m == "Varlıklar":
        return [k for k, v in ASSETS.items() if "VARLIK" in v["lists"]]
    return []

active_syms = symbols_for_menu(menu)
lot_syms = [s for s in state.get("lots", {}).keys() if s in ASSETS]
fetch_syms = list(dict.fromkeys(active_syms + lot_syms + ([st.session_state.selected_asset] if st.session_state.selected_asset else [])))

@st.cache_data(ttl=30, show_spinner=False)
def cached_quotes(key_tuple: tuple[str, ...]):
    return get_quotes(list(key_tuple))

quotes = cached_quotes(tuple(fetch_syms)) if fetch_syms else {}

st.markdown("""
<style>
  header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="collapsedControl"], #MainMenu, footer { display: none !important; }
  .block-container { padding: 8px 8px 76px 8px !important; max-width: 430px !important; }
  .num { font-variant-numeric: tabular-nums; }
  .pos { color: #15803d; font-weight: 700; }
  .neg { color: #dc2626; font-weight: 700; }
  .ug-top {
    display: flex; justify-content: space-between; align-items: center;
    padding: 6px 4px 10px; border-bottom: 1px solid #f1f3f5;
  }
  .ug-nav {
    display: flex; gap: 6px; overflow-x: auto; padding: 8px 0;
    scrollbar-width: none;
  }
  .ug-nav::-webkit-scrollbar { display: none; }
  div[data-testid="stHorizontalBlock"] {
    display: flex !important; flex-direction: row !important; flex-wrap: nowrap !important;
    align-items: center !important; gap: 5px !important;
  }
  div[data-testid="stHorizontalBlock"] > div:first-child { flex: 1 1 auto !important; min-width: 0 !important; }
  div[data-testid="stHorizontalBlock"] > div:not(:first-child) { flex: 0 0 42px !important; width: 42px !important; }
  div.stButton > button {
    border-radius: 10px; padding: 7px 9px; font-weight: 600;
    text-align: left; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  div.stButton > button[kind="primary"] { background: #f97316; border-color: #f97316; color: #fff; }
  .ug-bottom {
    position: fixed; left: 0; right: 0; bottom: 0; z-index: 60;
    max-width: 430px; margin: 0 auto;
    background: #fff; border-top: 1px solid #e5e7eb;
    display: flex; justify-content: space-around; padding: 7px 4px 9px;
  }
</style>
""", unsafe_allow_html=True)

realized_total = sum(float(x["pnl"]) for x in state.get("realized_pnl", []))
unrealized_total = 0.0
for sym, lots in state.get("lots", {}).items():
    if lots and sym in quotes:
        unrealized_total += fifo_summary(lots, quotes[sym]["price"])["unrealized"]

pnl_cls = "pos" if (realized_total + unrealized_total) >= 0 else "neg"
st.markdown(
    f"<div class='ug-top num'>"
    f"<div><span style='font-size:19px;font-weight:700'>₺{realized_total + unrealized_total:,.2f}</span> "
    f"<span class='{pnl_cls}' style='font-size:12px'>Gerçekleşen {realized_total:+,.2f}₺</span></div>"
    f"<span style='font-size:12px;color:#6b7280'>⏱ 🔔</span>"
    f"</div>",
    unsafe_allow_html=True
)

# Yatay menü şeridi
nav_cols = st.columns(len(MENUS))
for i, m in enumerate(MENUS):
    if nav_cols[i].button(m, key=f"nav_{m}", type="primary" if menu == m else "secondary"):
        st.session_state.menu = m
        st.session_state.selected_asset = None
        st.rerun()

# Tıklanan varlık detay kartı (sadece fiyat, değişim, grafik ve alarm)
sel = st.session_state.selected_asset
if sel and sel in ASSETS and sel in quotes:
    meta = ASSETS[sel]
    q = quotes[sel]
    with st.container(border=True):
        c_title, c_close = st.columns([6, 1])
        c_title.markdown(f"**{sel}** · {meta['name']}  <span style='font-size:11px;color:#6b7280'>({q['status']})</span>", unsafe_allow_html=True)
        if c_close.button("✕", key="close_card"):
            st.session_state.selected_asset = None
            st.rerun()
        st.metric("Fiyat", f"{meta['unit']}{q['price']:,.2f}", f"%{q['day_pct']:+.2f}")
        tf = st.selectbox("Zaman Dilimi", ["1s", "4s", "1g", "1h"], key=f"tf_{sel}")
        base = q["price"]
        fig = go.Figure(data=[go.Candlestick(
            x=["T-4", "T-3", "T-2", "T-1", "Şimdi"],
            open=[base * 0.985, base * 0.992, base * 0.988, base * 0.996, base],
            high=[base * 1.012, base * 1.018, base * 1.011, base * 1.02, base * 1.006],
            low=[base * 0.975, base * 0.982, base * 0.978, base * 0.99, base * 0.994],
            close=[base * 0.992, base * 0.988, base * 0.996, base, base],
        )])
        fig.update_layout(height=220, margin=dict(l=6, r=6, t=12, b=6))
        st.plotly_chart(fig, use_container_width=True)
        target = st.number_input("Alarm Hedefi", value=float(round(base * 1.01, 2)), step=0.05, key=f"al_val_{sel}")
        if st.button("Alarm Kur", key=f"al_btn_{sel}", use_container_width=True):
            state["alarms"].append({
                "symbol": sym if (sym := sel) else sel,
                "target": target,
                "direction": ">=",
                "active": True,
                "triggered": False,
            })
            save_state(state)
            st.toast(f"{sel} alarmı kuruldu")

def render_rows(symbols: list[str], empty_msg: str):
    if not symbols:
        st.info(empty_msg)
        return
    for sym in symbols:
        meta = ASSETS[sym]
        q = quotes.get(sym, {"price": 0.0, "day_pct": 0.0, "status": ""})
        is_fav = sym in state["favorites"]
        sign = "+" if q["day_pct"] >= 0 else ""
        label = f"{sym}   {meta['unit']}{q['price']:,.2f}   {sign}{q['day_pct']:.2f}%"
        c_row, c_fav, c_al = st.columns([6, 1, 1])
        if c_row.button(label, key=f"row_{sym}", use_container_width=True):
            st.session_state.selected_asset = sym
            st.rerun()
        if c_fav.button("★" if is_fav else "☆", key=f"fav_{sym}"):
            if is_fav:
                state["favorites"].remove(sym)
            else:
                state["favorites"].append(sym)
            save_state(state)
            st.rerun()
        if c_al.button("🔔", key=f"al_{sym}"):
            state["alarms"].append({
                "symbol": sym,
                "target": round(q["price"] * 1.01, 2),
                "direction": ">=",
                "active": True,
                "triggered": False,
            })
            save_state(state)
            st.toast(f"{sym} alarmı eklendi")

if menu == "Favorilerim":
    render_rows(state["favorites"], "Favorilerim boş. Diğer listelerden ☆ ile ekleyebilirsin.")
    if state["favorites"]:
        with st.expander("↕️ Favori Sıralamasını Düzenle"):
            order = st.multiselect("Sıra", list(ASSETS.keys()), default=[s for s in state["favorites"] if s in ASSETS])
            if st.button("Sırayı Kaydet", use_container_width=True):
                state["favorites"] = order
                save_state(state)
                st.rerun()
elif menu == "Endeksler":
    render_rows(active_syms, "Endeks bulunamadı.")
elif menu == "BIST 100":
    render_rows(active_syms, "BIST 100 listesi boş.")
elif menu == "BIST 30":
    render_rows(active_syms, "BIST 30 listesi boş.")
elif menu == "Varlıklar":
    render_rows(active_syms, "Varlık bulunamadı.")
elif menu == "Elimdekiler":
    bist_syms = [k for k, v in ASSETS.items() if v["market"] == "bist"]
    with st.form("trade_form"):
        sym = st.selectbox("Hisse", bist_syms)
        side = st.radio("İşlem", ["Al", "Sat"], horizontal=True)
        qty = st.number_input("Lot", min_value=1, step=1, value=10, format="%d")
        default_px = float(quotes.get(sym, {}).get("price") or 100.0)
        price = st.number_input("Fiyat", min_value=0.01, value=default_px)
        if st.form_submit_button("Kaydet", use_container_width=True):
            lots = state["lots"].setdefault(sym, [])
            if side == "Al":
                lots.append({"qty": int(qty), "price": float(price), "date": "2026-12-22"})
            else:
                new_lots, pnl = apply_fifo_sell(lots, int(qty), float(price))
                state["lots"][sym] = new_lots
                state["realized_pnl"].append({"symbol": sym, "pnl": pnl, "closed_at": "2026-12-22"})
            save_state(state)
            st.rerun()

    for sym, lots in list(state.get("lots", {}).items()):
        if not lots or sym not in quotes:
            continue
        q = quotes[sym]
        s = fifo_summary(lots, q["price"])
        st.markdown(f"**{sym}** · {int(s['qty'])} lot · Ort ₺{s['avg_cost']:.2f} · Açık K/Z: {s['unrealized']:+,.2f}₺")
        st.caption(f"FIFO Satış Önizleme (10 lot): {preview_fifo_sell(lots, min(10, int(s['qty'])), q['price']):+,.2f}₺")

    st.markdown("#### Kapanan Pozisyonlar")
    for r in state.get("realized_pnl", []):
        st.write(f"- **{r['symbol']}**: {float(r['pnl']):+,.2f}₺ ({r['closed_at']})")

