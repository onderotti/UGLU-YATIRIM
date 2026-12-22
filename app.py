import streamlit as st
import streamlit.components.v1 as components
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

MENUS = ["Favorilerim", "BIST 100", "BIST 30", "Endeksler", "Varlıklar", "Elimdekiler"]

# Query param ile menü / aksiyon yönetimi (mobilde tek dokunuş)
qp = st.query_params
if "menu" in qp and qp["menu"] in MENUS:
    st.session_state.menu = qp["menu"]
if "menu" not in st.session_state:
    st.session_state.menu = "Favorilerim"

state = load_state()

if "toggle_fav" in qp:
    sym = qp["toggle_fav"]
    if sym in ASSETS:
        if sym in state["favorites"]:
            state["favorites"].remove(sym)
        else:
            state["favorites"].append(sym)
        save_state(state)
    st.query_params.clear()
    st.query_params["menu"] = st.session_state.menu
    st.rerun()

if "toggle_alarm" in qp:
    sym = qp["toggle_alarm"]
    if sym in ASSETS:
        quotes_tmp = get_quotes()
        p = quotes_tmp[sym]["price"]
        state["alarms"].append({
            "symbol": sym,
            "target": round(p * 1.01, 2),
            "direction": ">=",
            "active": True,
            "triggered": False
        })
        save_state(state)
    st.query_params.clear()
    st.query_params["menu"] = st.session_state.menu
    st.rerun()

if "open_chart" in qp:
    sym = qp["open_chart"]
    if sym in ASSETS:
        st.session_state["selected_sym"] = sym
    st.query_params.clear()
    st.query_params["menu"] = st.session_state.menu
    st.rerun()

@st.cache_data(ttl=20, show_spinner=False)
def cached_quotes():
    return get_quotes()

quotes = cached_quotes()
menu = st.session_state.menu

# Alarm kontrolü (kapatana kadar uyarır)
triggered = []
for a in state["alarms"]:
    if a.get("active") and a["symbol"] in quotes:
        q = quotes[a["symbol"]]
        if not q["is_open"]:
            continue
        hit = (q["price"] >= a["target"]) if a["direction"] == ">=" else (q["price"] <= a["target"])
        if hit:
            a["triggered"] = True
            triggered.append((a, q["price"]))

if triggered:
    save_state(state)
    names = ", ".join(f"{a['symbol']} ({p})" for a, p in triggered)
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
    if st.button("🔔 Alarmı Kapat / Sustur", use_container_width=True):
        for a in state["alarms"]:
            if a.get("triggered"):
                a["active"] = False
                a["triggered"] = False
        save_state(state)
        st.rerun()

realized_total = sum(x["pnl"] for x in state["realized_pnl"])
unrealized_total = 0.0
for sym, lots in state["lots"].items():
    if lots and sym in quotes:
        unrealized_total += fifo_summary(lots, quotes[sym]["price"])["unrealized"]

# Streamlit varsayılan boşluklarını sıfırla + mobil liste CSS
st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
  header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="collapsedControl"], #MainMenu, footer { display: none !important; }
  .block-container { padding: 0 0 84px 0 !important; max-width: 430px !important; }
  html, body, [class*="css"] { font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; background: #ffffff; color: #111827; }
  .num { font-variant-numeric: tabular-nums; }

  .ug-top {
    position: sticky; top: 0; z-index: 50;
    background: #ffffff; border-bottom: 1px solid #eceef2;
    padding: 12px 14px 10px;
  }
  .ug-sum-row { display: flex; justify-content: space-between; align-items: baseline; }
  .ug-total { font-size: 20px; font-weight: 700; letter-spacing: -0.3px; }
  .ug-pnl { font-size: 13px; font-weight: 600; margin-left: 6px; }
  .ug-sub { font-size: 12px; color: #6b7280; margin-top: 2px; display: flex; justify-content: space-between; }

  .ug-nav {
    display: flex; gap: 6px; overflow-x: auto; padding: 8px 14px 10px;
    border-bottom: 1px solid #f1f3f5; background: #ffffff; scrollbar-width: none;
  }
  .ug-nav::-webkit-scrollbar { display: none; }
  .ug-chip {
    text-decoration: none; font-size: 12px; font-weight: 600;
    padding: 6px 11px; border-radius: 999px; white-space: nowrap;
    color: #374151; background: #f3f4f6;
  }
  .ug-chip.active { background: #fff7ed; color: #f97316; border: 1px solid #fdba74; }

  .ug-sec {
    padding: 12px 14px 6px; display: flex; justify-content: space-between; align-items: center;
    font-size: 15px; font-weight: 700;
  }
  .ug-sec small { font-size: 12px; font-weight: 500; color: #6b7280; }

  .ug-row {
    display: flex; align-items: center; gap: 11px;
    padding: 11px 14px; border-bottom: 1px solid #f3f4f6;
  }
  .ug-ico {
    width: 34px; height: 34px; border-radius: 50%;
    background: #eef2ff; color: #1e3a8a; font-size: 11px; font-weight: 700;
    display: flex; align-items: center; justify-content: center; flex-shrink: 0;
  }
  .ug-meta { flex: 1; min-width: 0; }
  .ug-sym { font-size: 15px; font-weight: 600; line-height: 1.2; }
  .ug-px { font-size: 13px; color: #6b7280; margin-top: 2px; }
  .ug-right { display: flex; align-items: center; gap: 8px; }
  .ug-chg { font-size: 14px; font-weight: 600; min-width: 62px; text-align: right; }
  .pos { color: #15803d; }
  .neg { color: #dc2626; }
  .ug-act {
    text-decoration: none; font-size: 14px; line-height: 1;
    padding: 6px; border-radius: 8px; border: 1px solid #e5e7eb; background: #fff;
  }
  .ug-act.fav-on { border-color: #f97316; background: #fff7ed; color: #f97316; }

  .ug-bottom {
    position: fixed; left: 0; right: 0; bottom: 0; z-index: 60;
    max-width: 430px; margin: 0 auto;
    background: #ffffff; border-top: 1px solid #e5e7eb;
    display: grid; grid-template-columns: repeat(4, 1fr); padding: 8px 4px 10px;
  }
  .ug-tab { text-decoration: none; text-align: center; font-size: 11px; font-weight: 600; color: #6b7280; }
  .ug-tab.active { color: #f97316; }
</style>
""", unsafe_allow_html=True)

pnl_cls = "pos" if (realized_total + unrealized_total) >= 0 else "neg"
st.markdown(f"""
<div class="ug-top num">
  <div class="ug-sum-row">
    <div>
      <span class="ug-total">₺{realized_total + unrealized_total:,.2f}</span>
      <span class="ug-pnl {pnl_cls}">Gerçekleşen: {realized_total:+,.2f} ₺</span>
    </div>
    <span style="font-size:11px;color:#6b7280;">{menu}</span>
  </div>
  <div class="ug-sub">
    <span>Açık K/Z: {unrealized_total:+,.2f} ₺</span>
    <span>Kapalı · Son Fiyat</span>
  </div>
</div>
<div class="ug-nav">
  {''.join(f'<a class="ug-chip {"active" if m==menu else ""}" href="?menu={m}" target="_self">{m}</a>' for m in MENUS)}
</div>
""", unsafe_allow_html=True)

def render_list(symbols, title):
    st.markdown(f'<div class="ug-sec"><span>{title}</span><small>{len(symbols)} varlık</small></div>', unsafe_allow_html=True)
    html_rows = []
    for sym in symbols:
        if sym not in ASSETS or sym not in quotes:
            continue
        meta = ASSETS[sym]
        q = quotes[sym]
        is_fav = sym in state["favorites"]
        cls = "pos" if q["day_pct"] >= 0 else "neg"
        fav_cls = "ug-act fav-on" if is_fav else "ug-act"
        html_rows.append(f"""
        <div class="ug-row num">
          <div class="ug-ico">{sym[:3]}</div>
          <div class="ug-meta">
            <div class="ug-sym">{sym}</div>
            <div class="ug-px">{meta['unit']}{q['price']:,.2f} · {q['status']}</div>
          </div>
          <div class="ug-right">
            <div class="ug-chg {cls}">%{q['day_pct']:+.2f}</div>
            <a class="{fav_cls}" href="?menu={menu}&toggle_fav={sym}" target="_self" title="Favori">★</a>
            <a class="ug-act" href="?menu={menu}&toggle_alarm={sym}" target="_self" title="Alarm">🔔</a>
            <a class="ug-act" href="?menu={menu}&open_chart={sym}" target="_self" title="Grafik">📈</a>
          </div>
        </div>
        """)
    st.markdown("".join(html_rows), unsafe_allow_html=True)

    if menu == "Favorilerim":
        with st.expander("↕️ Sıralamayı Düzenle"):
            order = st.multiselect("Sıra", list(ASSETS.keys()), default=[s for s in state["favorites"] if s in ASSETS])
            if st.button("Kaydet", use_container_width=True):
                state["favorites"] = order
                save_state(state)
                st.rerun()

    sel = st.session_state.get("selected_sym")
    if sel and sel in quotes:
        tf = st.selectbox("Zaman Dilimi", ["1s", "4s", "1g", "1h"], key="tf_q")
        base = quotes[sel]["price"]
        fig = go.Figure(data=[go.Candlestick(
            x=["T-4", "T-3", "T-2", "T-1", "Şimdi"],
            open=[base*0.98, base*0.99, base*0.985, base*0.995, base],
            high=[base*1.01, base*1.015, base*1.01, base*1.02, base*1.005],
            low=[base*0.97, base*0.98, base*0.975, base*0.99, base*0.995],
            close=[base*0.99, base*0.985, base*0.995, base, base],
        )])
        fig.update_layout(title=f"{sel} ({tf})", height=240, margin=dict(l=8, r=8, t=32, b=8))
        st.plotly_chart(fig, use_container_width=True)

if menu == "Favorilerim":
    render_list(state["favorites"], "Takip Ettiklerim")
elif menu == "BIST 100":
    render_list([k for k, v in ASSETS.items() if v["market"] == "bist"], "BIST 100")
elif menu == "BIST 30":
    render_list([k for k, v in ASSETS.items() if v["group"] == "BIST30"], "BIST 30")
elif menu in ("Endeksler", "Varlıklar"):
    render_list(["XU100", "XU030", "GRAM_ALTIN", "ONS_ALTIN", "GRAM_GUMUS", "ONS_GUMUS", "BRENT", "USDTRY", "EURTRY", "BTC", "ETH"], menu)
elif menu == "Elimdekiler":
    bist_syms = [k for k, v in ASSETS.items() if v["market"] == "bist"]
    with st.form("trade_form"):
        sym = st.selectbox("Hisse", bist_syms)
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

    for sym, lots in list(state["lots"].items()):
        if not lots or sym not in quotes:
            continue
        q = quotes[sym]
        s = fifo_summary(lots, q["price"])
        st.markdown(
            f'<div class="ug-row num"><div class="ug-ico">{sym[:3]}</div>'
            f'<div class="ug-meta"><div class="ug-sym">{sym} · {s["qty"]:.0f} lot</div>'
            f'<div class="ug-px">Ort ₺{s["avg_cost"]:.2f} · G %{q["day_pct"]:+.2f} · H %{q["week_pct"]:+.2f}</div></div>'
            f'<div class="ug-chg {"pos" if s["unrealized"]>=0 else "neg"}">{s["unrealized"]:+,.0f}₺</div></div>',
            unsafe_allow_html=True
        )
        st.caption(f"FIFO Satış Önizleme (10 lot): {preview_fifo_sell(lots, min(10.0, s['qty']), q['price']):+,.2f} ₺")

    st.markdown('<div class="ug-sec"><span>Kapanan Pozisyonlar</span></div>', unsafe_allow_html=True)
    for r in state["realized_pnl"]:
        st.markdown(f'<div class="ug-row num"><div class="ug-meta"><b>{r["symbol"]}</b> · {r["closed_at"]}</div><div class="ug-chg pos">{r["pnl"]:+,.2f} ₺</div></div>', unsafe_allow_html=True)

st.markdown(f"""
<div class="ug-bottom">
  <a class="ug-tab {'active' if menu=='Favorilerim' else ''}" href="?menu=Favorilerim" target="_self">Favoriler</a>
  <a class="ug-tab {'active' if menu=='BIST 100' else ''}" href="?menu=BIST 100" target="_self">BIST 100</a>
  <a class="ug-tab {'active' if menu=='Varlıklar' else ''}" href="?menu=Varlıklar" target="_self">Varlıklar</a>
  <a class="ug-tab {'active' if menu=='Elimdekiler' else ''}" href="?menu=Elimdekiler" target="_self">Elimdekiler</a>
</div>
""", unsafe_allow_html=True)
a
