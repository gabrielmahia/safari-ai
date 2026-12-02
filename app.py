import streamlit as st
import html, os

import providers

st.set_page_config(page_title="Safari AI — Usafiri Kenya", page_icon="🚌", layout="centered")
st.markdown("""<style>
.stApp{background:#0a0c10;color:#e8edf5}
.s-card{background:#0d1117;border:1px solid #30363d;border-radius:10px;padding:14px 18px;margin:8px 0}
.stButton>button{background:#f0883e;color:#0d1117;border:none;border-radius:8px;padding:10px 24px;font-weight:800;width:100%}
</style>""", unsafe_allow_html=True)

def _secret(name):
    """Read a Streamlit secret, falling back to the environment; never crash when no secrets file exists."""
    try:
        v = st.secrets.get(name)
    except Exception:
        v = None
    return v or os.environ.get(name, "")

SYSTEM = "Wewe ni mshauri wa usafiri Kenya. Jibu kwa Kiswahili. Toa: njia za usafiri, bei za makadirio, muda wa safari, vidokezo vya usalama."

try:
    PROVIDERS = providers.providers_from_config(_secret)
    CONFIG_ERROR = ""
except ValueError as e:  # unsafe MODEL_BASE_URL: keep Gemini, show why the second provider is off
    PROVIDERS = providers.providers_from_config(lambda k: "" if k.startswith("MODEL_") else _secret(k))
    CONFIG_ERROR = str(e)

def ask(q):
    text, _source = providers.ask(SYSTEM, q, PROVIDERS)
    return html.escape(text)

st.markdown("# 🚌 Safari AI")
st.markdown("**Msaada wa Usafiri Kenya**")
if CONFIG_ERROR:
    st.warning(f"Mtoa huduma wa pili amezimwa: {CONFIG_ERROR}")
tab1,tab2,tab3,tab4 = st.tabs(["🗺️ Njia ya Safari","🚂 SGR","🚗 NTSA","⛽ Bei za Mafuta"])

with tab1:
    origin = st.text_input("Kutoka:", placeholder="Mfano: Nairobi CBD")
    dest = st.text_input("Kwenda:", placeholder="Mfano: Kisumu")
    transport = st.multiselect("Aina ya usafiri:", ["Matatu","Basi","SGR","Ndege","Meli/ferry"], default=["Matatu","Basi"])
    if st.button("🗺️ Pata Njia", key="route_btn") and origin and dest:
        with st.spinner("..."): result = ask(f"Safari kutoka {origin} kwenda {dest} kwa {', '.join(transport)} Kenya. Toa: njia, bei, muda, terminals/stages, vidokezo vya usalama.")
        st.markdown(f'<div class="s-card">{result.replace(chr(10),"<br>")}</div>', unsafe_allow_html=True)

with tab2:
    sgr_q = st.selectbox("Swali la SGR:", ["Bei za tiketi Nairobi-Mombasa","Ratiba ya treni","Jinsi ya kufanya booking online","Tiketi za SGR — masharti","Safari Nairobi-Kisumu kwa SGR"])
    if st.button("🚂 Pata Habari za SGR", key="sgr_btn"):
        with st.spinner("..."): result = ask(sgr_q + " Kenya SGR (Standard Gauge Railway). Toa habari za kisasa zaidi.")
        st.markdown(f'<div class="s-card">{result.replace(chr(10),"<br>")}</div>', unsafe_allow_html=True)

with tab3:
    ntsa_q = st.selectbox("Huduma ya NTSA:", ["Jinsi ya kupata leseni ya udereva","Jinsi ya kulipa faini ya NTSA","Smart DL — jinsi ya kuomba","Usajili wa gari jipya","Uhamisho wa umiliki wa gari","Tathmini ya hali ya gari (vehicle inspection)"])
    if st.button("🚗 Habari za NTSA", key="ntsa_btn"):
        with st.spinner("..."): result = ask(ntsa_q + " Kenya. Toa hatua, gharama, muda, na mahali pa kwenda.")
        st.markdown(f'<div class="s-card">{result.replace(chr(10),"<br>")}</div>', unsafe_allow_html=True)

with tab4:
    if st.button("⛽ Bei za Mafuta Leo", key="fuel_btn"):
        with st.spinner("..."): result = ask("Bei za mafuta Kenya leo (petrol, diesel, kerosene). Toa bei kwa EPRAsettings, ni nani anayeweka bei, na jinsi unavyobadilika kila mwezi.")
        st.markdown(f'<div class="s-card">{result.replace(chr(10),"<br>")}</div>', unsafe_allow_html=True)

st.markdown("---")
st.caption("🚌 Safari AI v1.0 | NTSA: ntsa.go.ke | SGR: krc.co.ke | MIT")
