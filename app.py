import json
import urllib.parse
from datetime import datetime

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf

from engine import (
    ASSETS, apply_fifo_sell, fifo_summary, get_quotes,
    load_state, preview_fifo_sell, save_state
)

st.set_page_config(
    page_title="UGLUYATIRIM",
    page_icon="📈",
    layout="centered",
    initial_sidebar_state="collapsed"
)

MENUS = ["Favorilerim", "BIST 100", "BIST 30", "Endeksler", "Varlıklar", "Elimdekiler"]
if "menu" not in st.session_state:
    st.session_state.menu = "Favorilerim"
if "selected_asset" not in st.session_state:
    st.session_state.selected_asset = None
if "search_open" not in st.session_state:
    st.session_state.search_open = False
if "dismissed_alarms" not in st.session_state:
    st.session_state.dismissed_alarms = []

state = load_state()
state.setdefault("favorites", [])
state.setdefault("lots", {})
state.setdefault("realized_pnl", [])
state.setdefault("alarms", [])

# Drag-and-drop favori sıralaması geri dönüşü
fav_order_param = st.query_params.get("fav_order")
if fav_order_param:
    try:
        parsed = json.loads(urllib.parse.unquote(fav_order_param))
        if isinstance(parsed, list):
            clean = [s for s in parsed if s in ASSETS]
            if clean and clean != state["favorites"]:
                state["favorites"] = clean
                save_state(state)
    except Exception:
        pass
    finally:
        st.query_params.pop("fav_order", None)

menu = st.session_state.menu


def symbols_for_menu(m: str) -> list[str]:
    if m == "Favorilerim":
        return [s for s in state["favorites"] if s in ASSETS]
    if m == "BIST 100":
        return [k for k, v in ASSETS.items() if "BIST100" in v.get("lists", [])]
    if m == "BIST 30":
        return [k for k, v in ASSETS.items() if "BIST30" in v.get("lists", [])]
    if m == "Endeksler":
        return [k for k, v in ASSETS.items() if "INDEX" in v.get("lists", [])]
    if m == "Varlıklar":
        return [k for k, v in ASSETS.items() if "VARLIK" in v.get("lists", [])]
    return []


active_syms = symbols_for_menu(menu)
lot_syms = [s for s in state.get("lots", {}).keys() if s in ASSETS]
alarm_syms = [a.get("symbol") for a in state.get("alarms", []) if a.get("active") and a.get("symbol") in ASSETS]
all_asset_syms = list(ASSETS.keys()) if st.session_state.search_open else []

fetch_syms = list(dict.fromkeys(
    active_syms
    + lot_syms
    + alarm_syms
    + all_asset_syms
    + ([st.session_state.selected_asset] if st.session_state.selected_asset else [])
))


@st.cache_data(ttl=30, show_spinner=False)
def cached_quotes(key_tuple: tuple[str, ...]):
    return get_quotes(list(key_tuple))


@st.cache_data(ttl=120, show_spinner=False)
def get_candles(yf_ticker: str, tf: str) -> pd.DataFrame:
    tf_map = {
        "4s": ("3mo", "60m"),
        "1g": ("6mo", "1d"),
        "1s": ("1mo", "60m"),
        "1h": ("2y", "1wk"),
    }
    period, interval = tf_map.get(tf, ("6mo", "1d"))
    try:
        df = yf.Ticker(yf_ticker).history(period=period, interval=interval, auto_adjust=False)
        if df is None or df.empty:
            return pd.DataFrame()
        if tf == "4s":
            df = df.resample("4h").agg({
                "Open": "first",
                "High": "max",
                "Low": "min",
                "Close": "last",
            }).dropna()
        return df.tail(60)
    except Exception:
        return pd.DataFrame()


quotes = cached_quotes(tuple(fetch_syms)) if fetch_syms else {}

# Kapatılana kadar çalan alarm kontrolü
triggered_alarms = []
for idx, al in enumerate(state.get("alarms", [])):
    if not al.get("active"):
        continue
    sym = al.get("symbol")
    if sym not in quotes:
        continue
    px = float(quotes[sym].get("price", 0.0))
    target = float(al.get("target", 0.0))
    direction = al.get("direction", ">=")
    hit = (px >= target) if direction == ">=" else (px <= target)
    if hit:
        al["triggered"] = True
        triggered_alarms.append((idx, al, px))

if triggered_alarms:
    save_state(state)
    components.html(
        """
        <script>
          (function() {
            if (window.__ugAlarmTimer) return;
            const ctx = new (window.AudioContext || window.webkitAudioContext)();
            function beep() {
              try {
                const o = ctx.createOscillator();
                const g = ctx.createGain();
                o.type = "sine";
                o.frequency.value = 880;
                g.gain.value = 0.08;
                o.connect(g); g.connect(ctx.destination);
                o.start();
                setTimeout(() => { o.stop(); }, 220);
              } catch (e) {}
            }
            beep();
            window.__ugAlarmTimer = setInterval(beep, 1800);
          })();
        </script>
        """,
        height=0
    )
    for idx, al, px in triggered_alarms:
        with st.container(border=True):
            c1, c2 = st.columns([5, 2])
            c1.markdown(
                f"🔔 **ALARM ÇALIYOR:** {al['symbol']} hedef {al['target']:,.2f} "
                f"(Anlık: {px:,.2f})"
            )
            if c2.button("Kapat", key=f"stop_al_{idx}", use_container_width=True):
                state["alarms"][idx]["active"] = False
                save_state(state)
                components.html(
                    "<script>if (window.__ugAlarmTimer) { clearInterval(window.__ugAlarmTimer); window.__ugAlarmTimer = null; }</script>",
                    height=0
                )
                st.rerun()

st.markdown("""
<style>
  header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="collapsedControl"], #MainMenu, footer { display: none !important; }
  .block-container { padding: 8px 10px 76px 10px !important; max-width: 440px !important; }
  .num { font-variant-numeric: tabular-nums; }
  .pos { color: #16a34a; font-weight: 700; }
  .neg { color: #dc2626; font-weight: 700; }
  .ug-top {
    display: flex; justify-content: space-between; align-items: center;
    padding: 4px 2px 10px 2px;
  }
  .ug-tabs {
    display: flex; gap: 18px; overflow-x: auto; white-space: nowrap;
    border-bottom: 1px solid #eceef2; padding-bottom: 6px; margin-bottom: 8px;
    scrollbar-width: none;
  }
  .ug-tabs::-webkit-scrollbar { display: none; }
  div.stButton > button[kind="primary"] {
    background: #f97316 !important; border-color: #f97316 !important; color: #fff !important;
  }
  .ug-row-wrap {
    border-bottom: 1px solid #f1f3f5;
    padding: 6px 0;
  }
  .ug-pct-right {
    text-align: right; font-size: 15px; font-weight: 700;
    padding-top: 8px; font-variant-numeric: tabular-nums;
  }
</style>
""", unsafe_allow_html=True)

realized_total = sum(float(x.get("pnl", 0.0)) for x in state.get("realized_pnl", []))
unrealized_total = 0.0
cost_total = 0.0
for sym, lots in state.get("lots", {}).items():
    if lots and sym in quotes:
        s = fifo_summary(lots, quotes[sym]["price"])
        unrealized_total += float(s["unrealized"])
        cost_total += float(s["qty"]) * float(s["avg_cost"])

total_pnl = realized_total + unrealized_total
pnl_pct = (total_pnl / cost_total * 100.0) if cost_total > 0 else 0.0
pnl_cls = "pos" if total_pnl >= 0 else "neg"
pnl_sign = "+" if total_pnl >= 0 else "-"

# Üst başlık: bakiye + fark + sağda arama butonu
top_l, top_r = st.columns([6.5, 1.5])
top_l.markdown(
    f"<div class='ug-top num'>"
    f"<div><span style='font-size:20px;font-weight:700'>₺{max(0.0, cost_total + total_pnl):,.2f}</span> "
    f"<span class='{pnl_cls}' style='font-size:13px'>{pnl_sign}₺{abs(total_pnl):,.2f} ({pnl_sign}%{abs(pnl_pct):.2f})</span></div>"
    f"</div>",
    unsafe_allow_html=True
)
if top_r.button("🔍", key="toggle_search", use_container_width=True):
    st.session_state.search_open = not st.session_state.search_open
    st.rerun()

# Yatay kaydırılabilir menü şeridi (2 satır 3'er buton yerine kompakt tek satır)
menu_cols = st.columns(len(MENUS))
for i, m in enumerate(MENUS):
    if menu_cols[i].button(
        m,
        key=f"menu_{m}",
        type="primary" if menu == m else "secondary",
        use_container_width=True
    ):
        st.session_state.menu = m
        st.session_state.selected_asset = None
        st.rerun()

# Arama kutusu
if st.session_state.search_open:
    q_text = st.text_input("Varlık ara", placeholder="XU030, ASELS, BTC, Gram Altın...", key="search_input").strip().lower()
    if q_text:
        matches = [
            k for k, v in ASSETS.items()
            if q_text in k.lower() or q_text in v.get("name", "").lower()
        ][:12]
        if matches:
            for sym in matches:
                meta = ASSETS[sym]
                px = float(quotes.get(sym, {}).get("price", 0.0))
                c_a, c_b, c_c = st.columns([4, 1.5, 1.5])
                c_a.markdown(f"**{sym}** · {meta['name']} ({meta['unit']}{px:,.2f})")
                is_fav = sym in state["favorites"]
                if c_b.button("★" if is_fav else "☆", key=f"sr_fav_{sym}"):
                    if is_fav:
                        state["favorites"].remove(sym)
                    else:
                        state["favorites"].append(sym)
                    save_state(state)
                    st.rerun()
                if c_c.button("Aç", key=f"sr_open_{sym}"):
                    st.session_state.selected_asset = sym
                    st.session_state.search_open = False
                    st.rerun()
        else:
            st.caption("Eşleşen varlık bulunamadı.")

# Detay kartı
sel = st.session_state.selected_asset
if sel and sel in ASSETS and sel in quotes:
    meta = ASSETS[sel]
    q = quotes[sel]
    price_val = float(q.get("price", 0.0))
    day_pct = float(q.get("day_pct", 0.0))
    with st.container(border=True):
        top_a, top_b = st.columns([6, 1])
        top_a.markdown(f"**{sel}** · {meta['name']} ({q.get('status', '')})")
        if top_b.button("✕", key="close_detail"):
            st.session_state.selected_asset = None
            st.rerun()
        st.metric("Son Fiyat", f"{meta['unit']}{price_val:,.2f}", f"%{day_pct:+.2f}")
        tf = st.selectbox("Zaman Dilimi", ["4s", "1g", "1s", "1h"], key=f"tf_{sel}")
        yf_ticker = meta.get("yf") or meta.get("ticker") or sel
        df_c = get_candles(yf_ticker, tf)
        if not df_c.empty:
            fig = go.Figure(data=[go.Candlestick(
                x=df_c.index,
                open=df_c["Open"],
                high=df_c["High"],
                low=df_c["Low"],
                close=df_c["Close"],
                increasing_line_color="#16a34a",
                decreasing_line_color="#dc2626",
            )])
            fig.update_layout(height=230, margin=dict(l=6, r=6, t=10, b=6), xaxis_rangeslider_visible=False)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.caption("Mum verisi alınamadı.")

        target = st.number_input(
            "Alarm Hedefi",
            value=float(round(price_val * 1.01, 2)) if price_val > 0 else 1.0,
            step=0.05,
            key=f"al_target_{sel}"
        )
        if st.button("Alarm Kur", key=f"al_save_{sel}", use_container_width=True):
            state["alarms"].append({
                "symbol": sel,
                "target": float(target),
                "direction": ">=" if target >= price_val else "<=",
                "active": True,
                "triggered": False,
            })
            save_state(state)
            st.toast(f"{sel} alarmı kuruldu")


def avatar_badge(sym: str, market: str) -> str:
    colors = {
        "index": "#e11d48",
        "bist": "#1d4ed8",
        "crypto": "#f59e0b",
        "metal": "#ca8a04",
    }
    bg = colors.get(market, "#374151")
    label = sym[:2].upper()
    return (
        f"<span style='display:inline-flex;align-items:center;justify-content:center;"
        f"width:34px;height:34px;border-radius:999px;background:{bg};color:#fff;"
        f"font-size:11px;font-weight:700;flex-shrink:0'>{label}</span>"
    )


def render_clean_list(symbols: list[str], empty_msg: str, section_title: str):
    st.markdown(
        f"<div style='display:flex;justify-content:space-between;align-items:center;"
        f"padding:6px 2px;border-bottom:1px solid #eceef2;margin-bottom:2px'>"
        f"<div><div style='font-weight:700;font-size:15px'>{section_title}</div>"
        f"<div style='font-size:12px;color:#6b7280'>{len(symbols)} varlık</div></div>"
        f"<span style='color:#6b7280;font-size:13px'>⌄</span></div>",
        unsafe_allow_html=True
    )
    if not symbols:
        st.info(empty_msg)
        return

    for sym in symbols:
        meta = ASSETS[sym]
        q = quotes.get(sym, {"price": 0.0, "day_pct": 0.0, "status": ""})
        px = float(q.get("price", 0.0))
        pct = float(q.get("day_pct", 0.0))
        pct_cls = "pos" if pct >= 0 else "neg"
        sign = "+" if pct > 0 else ("-" if pct < 0 else "")
        unit = "" if meta.get("market") == "index" else meta.get("unit", "₺")

        st.markdown("<div class='ug-row-wrap'>", unsafe_allow_html=True)
        c_icon, c_info, c_pct, c_fav = st.columns([1.0, 4.2, 2.0, 0.9])
        c_icon.markdown(avatar_badge(sym, meta.get("market", "bist")), unsafe_allow_html=True)
        if c_info.button(f"{sym}\n{unit}{px:,.2f}", key=f"row_{menu}_{sym}", use_container_width=True):
            st.session_state.selected_asset = sym
            st.rerun()
        c_pct.markdown(
            f"<div class='ug-pct-right {pct_cls}'>{sign}%{abs(pct):.2f}</div>",
            unsafe_allow_html=True
        )
        is_fav = sym in state["favorites"]
        if c_fav.button("★" if is_fav else "☆", key=f"fav_{menu}_{sym}", use_container_width=True):
            if is_fav:
                state["favorites"].remove(sym)
            else:
                state["favorites"].append(sym)
            save_state(state)
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)


def render_drag_favorites(symbols: list[str]):
    items_payload = []
    for sym in symbols:
        meta = ASSETS[sym]
        q = quotes.get(sym, {"price": 0.0, "day_pct": 0.0})
        items_payload.append({
            "sym": sym,
            "name": meta.get("name", sym),
            "unit": "" if meta.get("market") == "index" else meta.get("unit", "₺"),
            "price": float(q.get("price", 0.0)),
            "pct": float(q.get("day_pct", 0.0)),
        })

    payload_json = json.dumps(items_payload, ensure_ascii=False)
    components.html(
        f"""
        <div id="ug-fav-list" style="font-family:system-ui,-apple-system,sans-serif;"></div>
        <script>
          (function() {{
            const data = {payload_json};
            const listEl = document.getElementById("ug-fav-list");
            let dragIdx = null;
            let holdTimer = null;
            let dragActive = false;

            function render() {{
              listEl.innerHTML = "";
              data.forEach((item, idx) => {{
                const row = document.createElement("div");
                row.draggable = true;
                row.dataset.idx = idx;
                row.style.cssText = "display:flex;justify-content:space-between;align-items:center;padding:10px 4px;border-bottom:1px solid #f1f3f5;user-select:none;touch-action:none;background:#fff;";
                const pos = item.pct >= 0;
                const sign = item.pct > 0 ? "+" : (item.pct < 0 ? "-" : "");
                row.innerHTML = `
                  <div style="display:flex;align-items:center;gap:10px;">
                    <span style="color:#9ca3af;font-size:15px;">⋮⋮</span>
                    <div>
                      <div style="font-weight:700;font-size:15px;color:#111827;">${{item.sym}}</div>
                      <div style="font-size:12px;color:#6b7280;">${{item.unit}}${{item.price.toLocaleString("tr-TR", {{minimumFractionDigits:2, maximumFractionDigits:2}})}}</div>
                    </div>
                  </div>
                  <div style="font-weight:700;font-size:15px;color:${{pos ? "#16a34a" : "#dc2626"}};">${{sign}}%${{Math.abs(item.pct).toFixed(2)}}</div>
                `;
                row.addEventListener("pointerdown", () => {{
                  holdTimer = setTimeout(() => {{
                    dragActive = true;
                    dragIdx = idx;
                    row.style.boxShadow = "0 6px 18px rgba(0,0,0,0.12)";
                    row.style.transform = "scale(1.02)";
                  }}, 380);
                }});
                const cancelHold = () => {{ if (holdTimer) clearTimeout(holdTimer); }};
                row.addEventListener("pointerup", cancelHold);
                row.addEventListener("pointerleave", cancelHold);

                row.addEventListener("dragstart", (e) => {{
                  dragIdx = idx;
                  e.dataTransfer.effectAllowed = "move";
                }});
                row.addEventListener("dragover", (e) => {{
                  e.preventDefault();
                  row.style.borderTop = "2px solid #f97316";
                }});
                row.addEventListener("dragleave", () => {{
                  row.style.borderTop = "";
                }});
                row.addEventListener("drop", (e) => {{
                  e.preventDefault();
                  row.style.borderTop = "";
                  const targetIdx = Number(row.dataset.idx);
                  if (dragIdx === null || dragIdx === targetIdx) return;
                  const moved = data.splice(dragIdx, 1)[0];
                  data.splice(targetIdx, 0, moved);
                  dragIdx = null;
                  dragActive = false;
                  render();
                  const order = data.map(x => x.sym);
                  const url = new URL(window.parent.location.href);
                  url.searchParams.set("fav_order", encodeURIComponent(JSON.stringify(order)));
                  window.parent.location.replace(url.toString());
                }});
                listEl.appendChild(row);
              }});
            }}
            render();
          }})();
        </script>
        """,
        height=max(120, len(items_payload) * 62 + 16),
    )


if menu == "Favorilerim":
    fav_syms = [s for s in state["favorites"] if s in ASSETS]
    render_clean_list(fav_syms, "Favorilerim boş. Diğer sekmelerden ★ ile ekleyebilirsin.", "Favorilerim")
    if fav_syms:
        st.caption("Basılı tutup sürükleyerek sırayı değiştirebilirsin:")
        render_drag_favorites(fav_syms)
        with st.expander("↕️ Alternatif Sıra Seçici"):
            order = st.multiselect("Sıra", all_asset_syms or list(ASSETS.keys()), default=fav_syms)
            if st.button("Sırayı Kaydet", use_container_width=True):
                state["favorites"] = order
                save_state(state)
                st.rerun()
elif menu == "BIST 100":
    render_clean_list(active_syms, "BIST 100 listesi boş.", "BIST 100")
elif menu == "BIST 30":
    render_clean_list(active_syms, "BIST 30 listesi boş.", "BIST 30")
elif menu == "Endeksler":
    render_clean_list(active_syms, "Endeks bulunamadı.", "Endeksler")
elif menu == "Varlıklar":
    render_clean_list(active_syms, "Varlık bulunamadı.", "Varlıklar")
elif menu == "Elimdekiler":
    bist_syms = [k for k, v in ASSETS.items() if v.get("market") == "bist"]
    with st.form("trade_form"):
        sym = st.selectbox("Hisse", bist_syms)
        side = st.radio("İşlem", ["Al", "Sat"], horizontal=True)
        qty = st.number_input("Lot", min_value=1, step=1, value=10, format="%d")
        raw_px = quotes.get(sym, {}).get("price")
        default_px = float(raw_px) if raw_px and float(raw_px) > 0 else 1.0
        price = st.number_input("Fiyat", min_value=0.01, value=default_px)
        today_str = datetime.now().strftime("%Y-%m-%d")
        if st.form_submit_button("K
