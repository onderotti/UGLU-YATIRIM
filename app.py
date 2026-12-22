import streamlit as st
import streamlit.components.v1 as components
import plotly.graph_objects as go
from engine import (
    ASSETS, load_state, save_state, get_quotes,
    fifo_summary, preview_fifo_sell, apply_fifo_sell
)

st.set_page_config(page_title="UGLUYATIRIM", page_icon="📈", layout="centered", initial_sidebar_state="collapsed")

st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap');
  html, body, [class*="css"] { font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; }
  .num { font-variant-numeric: tabular-nums; }
  .row-card {
    background:#fff; border:1px solid #e5e7eb; border-radius:12px;
    padding:10px 12px; margin-bottom:8px; color:#111827;
  }
  .pill-closed { font-size:11px; background:#f3f4f6; color:#4b5563; padding:2px 8px; border-radius:999px; }
  .pill-open { font-size:11px; background:#ecfdf5; color:#15803d; padding:2px 8px; border-radius:999px; }
  .pos { color:#15803d; font-weight:700; }
  .neg { color:#dc2626; font-weight:700; }
  div.stButton > button[kind="primary"] { background:#f97316; border-color:#f97316; }
</style>
""", unsafe_allow_html=True)

state = load_state()
quotes = get_quotes()

with st.sidebar:
    st.markdown("### UGLUYATIRIM")
    menu = st.radio(
        "Menü",
        ["Favorilerim", "BIST 100", "BIST 30", "Endeksler", "Varlıklar", "Elimdekiler"],
        label_visibility="collapsed"
    )
    auto_refresh = st.checkbox("Piyasa açıkken sürekli yenile (15 sn)", value=True)

triggered_alarms = []
for a in state["alarms"]:
    if a.get("active"):
        p = quotes[a["symbol"]]["price"]
        hit = (p >= a["target"]) if a["direction"] == ">=" else (p <= a["target"])
        if hit:
            a["triggered"] = True
            triggered_alarms.append((a, p))

if triggered_alarms:
    save_state(state)
    names = ", ".join(f"{a['symbol']} ({p})" for a, p in triggered_alarms)
    st.error(f"🔔 ALARM TETİKLENDİ (Kapatana kadar uyarır): {names}")
    components.html("""
        <script>
          try {
            const ctx = new (window.AudioContext || window.webkitAudioContext)();
            const osc = ctx.createOscillator();
            osc.type = 'sine'; osc.frequency.value = 880;
            osc.connect(ctx.destination); osc.start();
            setTimeout(() => { osc.stop(); ctx.close(); }, 600);
          } catch(e) {}
        </script>
    """, height=0)
    if st.button("🔔 Alarmı Kapat / Sustur", type="primary", use_container_width=True):
        for a in state["alarms"]:
            if a.get("triggered"):
                a["active"] = False
                a["triggered"] = False
        save_state(state)
        st.rerun()

realized_total = sum(x["pnl"] for x in state["realized_pnl"])
unrealized_total = 0.0
for sym, lots in state["lots"].items():
    if lots:
        unrealized_total += fifo_summary(lots, quotes[sym]["price"])["unrealized"]

c1, c2 = st.columns([2, 1])
c1.markdown(f"<div class='num'><b>{menu}</b> · Gerçekleşen K/Z: <span class='{'pos' if realized_total>=0 else 'neg'}'>{realized_total:+,.2f} ₺</span></div>", unsafe_allow_html=True)
c2.caption(f"Açık K/Z: {unrealized_total:+,.2f} ₺")

def render_rows(symbols, allow_reorder=False):
    if allow_reorder:
        with st.expander("↕️ Favori Sıralamasını Değiştir"):
            new_order = st.multiselect("Sırayı düzenle", options=list(ASSETS.keys()), default=state["favorites"])
            if st.button("Sıralamayı Kaydet"):
                state["favorites"] = new_order
                save_state(state)
                st.rerun()

    for sym in symbols:
        meta = ASSETS[sym]
        q = quotes[sym]
        is_fav = sym in state["favorites"]
        pct_cls = "pos" if q["day_pct"] >= 0 else "neg"
        pill = "<span class='pill-open'>Canlı</span>" if q["is_open"] else f"<span class='pill-closed'>{q['status']}</span>"

        st.markdown(
            f"<div class='row-card num'><b>{sym}</b> · {meta['name']} {pill}<br>"
            f"<span style='font-size:18px;font-weight:700'>{meta['unit']}{q['price']:,.2f}</span> "
            f"<span class='{pct_cls}'>%{q['day_pct']:+.2f}</span></div>",
            unsafe_allow_html=True
        )
        b1, b2, b3 = st.columns([1, 1, 2])
        if b1.button("🧡" if is_fav else "🤍", key=f"fav_{sym}"):
            if is_fav:
                state["favorites"].remove(sym)
            else:
                state["favorites"].append(sym)
            save_state(state)
            st.rerun()
        if b2.button("🔔", key=f"al_{sym}"):
            state["alarms"].append({"symbol": sym, "target": round(q["price"] * 1.01, 2), "direction": ">=", "active": True, "triggered": False})
            save_state(state)
            st.toast(f"{sym} için +%1 alarm kuruldu")
        if b3.button("Grafik (1s/4s/1g/1h)", key=f"ch_{sym}"):
            st.session_state["selected_sym"] = sym

    sel = st.session_state.get("selected_sym")
    if sel and sel in symbols:
        tf = st.selectbox("Zaman Dilimi", ["1s", "4s", "1g", "1h"], key="tf_sel")
        base = quotes[sel]["price"]
        fig = go.Figure(data=[go.Candlestick(
            x=["T-4", "T-3", "T-2", "T-1", "Şimdi"],
            open=[base*0.98, base*0.99, base*0.985, base*0.995, base],
            high=[base*1.01, base*1.015, base*1.01, base*1.02, base*1.005],
            low=[base*0.97, base*0.98, base*0.975, base*0.99, base*0.995],
            close=[base*0.99, base*0.985, base*0.995, base, base],
        )])
        fig.update_layout(title=f"{sel} ({tf})", height=260, margin=dict(l=10, r=10, t=35, b=10))
        st.plotly_chart(fig, use_container_width=True)

if menu == "Favorilerim":
    render_rows(state["favorites"], allow_reorder=True)
elif menu == "BIST 100":
    render_rows([k for k, v in ASSETS.items() if v["market"] == "bist"])
elif menu == "BIST 30":
    render_rows([k for k, v in ASSETS.items() if v["group"] == "BIST30"])
elif menu in ("Endeksler", "Varlıklar"):
    render_rows([k for k, v in ASSETS.items() if k in ("XU100", "XU030", "GRAM_ALTIN", "ONS_ALTIN", "GRAM_GUMUS", "ONS_GUMUS", "BRENT", "USDTRY", "EURTRY", "BTC", "ETH")])
elif menu == "Elimdekiler":
    with st.form("trade_form"):
        sym = st.selectbox("Hisse", [k for k, v in ASSETS.items() if v["market"] == "bist"])
        side = st.radio("İşlem", ["Al", "Sat"], horizontal=True)
        qty = st.number_input("Lot / Adet", min_value=1.0, step=1.0, value=10.0)
        price = st.number_input("Fiyat", min_value=0.01, value=float(quotes[sym]["price"]))
        submitted = st.form_submit_button("Kaydet")
        if submitted:
            lots = state["lots"].setdefault(sym, [])
            if side == "Al":
                lots.append({"qty": qty, "price": price, "date": "2026-12-22"})
            else:
                new_lots, pnl = apply_fifo_sell(lots, qty, price)
                state["lots"][sym] = new_lots
                state["realized_pnl"].append({"symbol": sym, "pnl": pnl, "closed_at": "2026-12-22"})
            save_state(state)
            st.rerun()

    for sym, lots in list(state["lots"].items()):
        if not lots:
            continue
        q = quotes[sym]
        s = fifo_summary(lots, q["price"])
        st.markdown(
            f"<div class='row-card num'><b>{sym}</b> · {s['qty']:.0f} lot · Ort: ₺{s['avg_cost']:.2f} · "
            f"Günlük: %{q['day_pct']:+.2f} · Haftalık: %{q['week_pct']:+.2f}<br>"
            f"Açık K/Z: <span class='{'pos' if s['unrealized']>=0 else 'neg'}'>{s['unrealized']:+,.2f} ₺</span></div>",
            unsafe_allow_html=True
        )
        st.caption(f"FIFO Satış Önizleme (10 lot @ {q['price']:.2f}): {preview_fifo_sell(lots, min(10.0, s['qty']), q['price']):+,.2f} ₺")

    st.markdown("#### Kapanan Pozisyonlar (Gerçekleşen K/Z)")
    for r in state["realized_pnl"]:
        st.write(f"- **{r['symbol']}**: {r['pnl']:+,.2f} ₺ ({r['closed_at']})")

if auto_refresh and any(q["is_open"] for q in quotes.values()):
    components.html("<script>setTimeout(()=>window.parent.location.reload(), 15000);</script>", height=0)
