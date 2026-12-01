import os
import time

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

# ---------------------------------
# 1. PAGE CONFIGURATION
# ---------------------------------

st.set_page_config(
    page_title="Crop AI | Smart Agriculture",
    page_icon="🌱",
    layout="wide",
)

# Set CROP_API_URL when the backend is hosted somewhere other than your laptop.
API_URL = os.environ.get("CROP_API_URL","https://crop-ai-smart-agriculture.onrender.com/predict")


# ---------------------------------
# 2. FIELD DEFINITIONS AND PRESETS
# ---------------------------------

FIELDS = {
    "N": dict(label="Nitrogen (N)", unit="kg/ha", lo=0.0, hi=140.0, step=1.0, default=90.0),
    "P": dict(label="Phosphorus (P)", unit="kg/ha", lo=5.0, hi=145.0, step=1.0, default=42.0),
    "K": dict(label="Potassium (K)", unit="kg/ha", lo=5.0, hi=205.0, step=1.0, default=43.0),
    "ph": dict(label="Soil pH", unit="", lo=0.0, hi=14.0, step=0.1, default=6.5),
    "temperature": dict(label="Temperature", unit="°C", lo=0.0, hi=50.0, step=0.1, default=20.8),
    "humidity": dict(label="Humidity", unit="%", lo=0.0, hi=100.0, step=0.1, default=82.0),
    "rainfall": dict(label="Rainfall", unit="mm", lo=0.0, hi=300.0, step=0.1, default=202.9),
}

# Rough starting points, close to typical values in the Kaggle crop dataset.
PRESETS = {
    "Rice paddy": dict(N=80, P=48, K=40, ph=6.4, temperature=23.7, humidity=82.3, rainfall=236.2),
    "Maize field": dict(N=78, P=48, K=20, ph=6.2, temperature=22.4, humidity=65.1, rainfall=85.8),
    "Chickpea plot": dict(N=40, P=68, K=80, ph=7.3, temperature=18.9, humidity=16.9, rainfall=80.1),
    "Coffee estate": dict(N=101, P=29, K=30, ph=6.8, temperature=25.5, humidity=58.9, rainfall=158.1),
    "Apple orchard": dict(N=21, P=134, K=200, ph=5.9, temperature=22.6, humidity=92.3, rainfall=112.7),
    "Cotton farm": dict(N=118, P=46, K=20, ph=6.9, temperature=24.0, humidity=79.8, rainfall=80.4),
}

CROP_EMOJI = {
    "rice": "🌾", "maize": "🌽", "chickpea": "🫘", "kidneybeans": "🫘", "pigeonpeas": "🫛",
    "mothbeans": "🫘", "mungbean": "🫛", "blackgram": "🫘", "lentil": "🫘",
    "pomegranate": "🍎", "banana": "🍌", "mango": "🥭", "grapes": "🍇", "watermelon": "🍉",
    "muskmelon": "🍈", "apple": "🍎", "orange": "🍊", "papaya": "🥭", "coconut": "🥥",
    "cotton": "☁️", "jute": "🌿", "coffee": "☕",
}

THEMES = {
    "Meadow (light)": dict(
        bg="#F1F6EC", surface="#FFFFFF", ink="#1F3B2D", muted="#5F7A68",
        primary="#1F6F4A", accent="#F2A81D", line="#D5E3CF", side="#E3EEDC",
        on_primary="#FFFFFF",
    ),
    "Night field (dark)": dict(
        bg="#0F1F1A", surface="#172B24", ink="#E6F2E8", muted="#9DB8A6",
        primary="#5FD08A", accent="#F5B83D", line="#2A4338", side="#0B1713",
        on_primary="#0B1713",
    ),
}


# ---------------------------------
# 3. STATE
# ---------------------------------

for key, f in FIELDS.items():
    st.session_state.setdefault(key, f["default"])
st.session_state.setdefault("page", "Home")
st.session_state.setdefault("history", [])
st.session_state.setdefault("last", None)
st.session_state.setdefault("sweep", None)


def apply_preset(name):
    for key, value in PRESETS[name].items():
        st.session_state[key] = float(value)


def start_with_preset(name):
    apply_preset(name)
    st.session_state["page"] = "Crop Prediction"


def current_values():
    return {k: float(st.session_state[k]) for k in FIELDS}


# ---------------------------------
# 4. STYLING
# ---------------------------------

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,700&family=DM+Sans:wght@400;500;700&display=swap');

.stApp { background: __bg__; }
.stApp, .stApp :is(p, label, li, button) { font-family: 'DM Sans', sans-serif; }
.stApp :is(p, label, li, h4, h5, h6) { color: __ink__; }
.stApp :is(h1, h2, h3) { font-family: 'Fraunces', serif; color: __ink__; letter-spacing: -0.01em; }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2rem; padding-bottom: 3rem; max-width: 1180px; }

[data-testid="stSidebar"] { background: __side__; border-right: 1px solid __line__; }
[data-testid="stSidebar"] :is(p, label, span, h1, h2, h3) { color: __ink__; }

[data-testid="stMetric"] {
    background: __surface__; border: 1px solid __line__; border-radius: 14px; padding: 14px 18px;
}
[data-testid="stMetricLabel"] p { color: __muted__; }
[data-testid="stMetricValue"] { color: __ink__; font-family: 'Fraunces', serif; }

.stButton > button, .stDownloadButton > button {
    background: __primary__; color: __on_primary__; border: 0; border-radius: 12px;
    font-weight: 700; padding: 0.6rem 1rem; transition: transform .12s ease, box-shadow .12s ease;
}
.stButton > button p, .stDownloadButton > button p { color: __on_primary__; }
.stButton > button:hover, .stDownloadButton > button:hover {
    transform: translateY(-2px); box-shadow: 0 8px 18px rgba(0,0,0,.18); color: __on_primary__;
}
.stButton > button:focus-visible { outline: 3px solid __accent__; outline-offset: 2px; }

.panel {
    background: __surface__; border: 1px solid __line__; border-radius: 18px; padding: 22px 24px; margin-bottom: 14px;
}
.panel h4 { margin: 0 0 4px 0; font-family: 'Fraunces', serif; }
.hint { color: __muted__; font-size: 14px; margin: 0; }

.hero-title { font-family: 'Fraunces', serif; font-size: 46px; font-weight: 700; line-height: 1.1; margin: 6px 0 8px 0; color: __ink__; }
.hero-sub { color: __muted__; font-size: 18px; max-width: 560px; margin-bottom: 18px; }

.scene { position: relative; height: 210px; border-radius: 18px; overflow: hidden; border: 1px solid __line__; }
.scene .sun { position: absolute; top: 18px; right: 28px; width: 46px; height: 46px; border-radius: 50%;
    background: __accent__; box-shadow: 0 0 40px 10px rgba(245,184,61,.55); }
.scene .cloud { position: absolute; height: 22px; width: 84px; border-radius: 20px; background: rgba(255,255,255,.85);
    animation: drift 18s linear infinite alternate; }
.scene .drop { position: absolute; top: 0; width: 2px; height: 14px; border-radius: 2px; background: rgba(40,90,140,.65);
    animation: fall 1.1s linear infinite; }
.scene .ground { position: absolute; left: 0; right: 0; bottom: 0; height: 58px; display: flex; }
.scene .ground div { display: flex; align-items: flex-end; justify-content: center; padding-bottom: 6px;
    font-size: 12px; font-weight: 700; color: rgba(255,255,255,.92); transition: flex-grow .5s ease; }
.scene .plants { position: absolute; left: 0; right: 0; bottom: 52px; text-align: center; font-size: 26px; letter-spacing: 6px; }
@keyframes fall { from { transform: translateY(-16px); opacity: 0; } 20% { opacity: .9; } to { transform: translateY(150px); opacity: 0; } }
@keyframes drift { from { transform: translateX(-14px); } to { transform: translateX(34px); } }

.caption { color: __muted__; font-size: 14px; margin: 8px 0 2px 0; }
.summary { font-family: 'Fraunces', serif; font-size: 21px; color: __ink__; margin: 4px 0 12px 0; }

.phbar { position: relative; height: 12px; border-radius: 8px; margin: 10px 0 4px 0;
    background: linear-gradient(90deg, #d9534f 0%, #f0ad4e 30%, #7bc67b 50%, #4aa3df 75%, #7e57c2 100%); }
.phbar .pin { position: absolute; top: -5px; width: 4px; height: 22px; border-radius: 3px; background: __ink__;
    transition: left .3s ease; }

.result { background: __primary__; border-radius: 20px; padding: 30px; text-align: center; }
.result .small { color: __on_primary__; opacity: .8; margin: 0; font-size: 16px; }
.result .crop { font-family: 'Fraunces', serif; font-size: 52px; font-weight: 700; color: __on_primary__; margin: 4px 0 0 0; }

.note { border-left: 4px solid __accent__; background: __surface__; border-radius: 10px; padding: 12px 16px; margin: 10px 0; }
.chip { display: inline-block; background: __surface__; border: 1px solid __line__; border-radius: 999px;
    padding: 6px 14px; margin: 3px 4px 3px 0; font-weight: 700; color: __ink__; }

@media (prefers-reduced-motion: reduce) { .scene .cloud, .scene .drop { animation: none; } }
</style>
"""


def inject_theme(name):
    css = CSS
    for key, value in THEMES[name].items():
        css = css.replace(f"__{key}__", value)
    st.markdown(css, unsafe_allow_html=True)


# ---------------------------------
# 5. HELPERS
# ---------------------------------

def scene_html(v):
    t, h, r = v["temperature"], v["humidity"], v["rainfall"]
    if t < 15:
        sky = ("#9DB7C9", "#DCE8EF")
    elif t < 25:
        sky = ("#7FC4E8", "#E6F4EA")
    elif t < 33:
        sky = ("#F7C86B", "#FCEBC8")
    else:
        sky = ("#F08A4B", "#FBD9A6")

    drops = int(min(36, r / 8))
    drop_html = "".join(
        f'<span class="drop" style="left:{(i + 0.5) * 100 / max(drops, 1):.1f}%;'
        f'animation-delay:{(i * 0.37) % 1.1:.2f}s"></span>'
        for i in range(drops)
    )
    clouds = int(h // 25)
    cloud_html = "".join(
        f'<span class="cloud" style="top:{14 + (i % 2) * 26}px;left:{8 + i * 22}%"></span>'
        for i in range(clouds)
    )
    sun = '<span class="sun"></span>' if t >= 15 and r < 220 else ""
    plants = "🌱" * 5 if r > 20 else "🌵" * 3

    total = max(v["N"] + v["P"] + v["K"], 1)
    ground = (
        f'<div style="flex-grow:{max(v["N"], 4) / total:.3f};background:#6B8E4E">N</div>'
        f'<div style="flex-grow:{max(v["P"], 4) / total:.3f};background:#8B5E3C">P</div>'
        f'<div style="flex-grow:{max(v["K"], 4) / total:.3f};background:#5B4636">K</div>'
    )
    return (
        f'<div class="scene" style="background:linear-gradient(180deg,{sky[0]},{sky[1]})">'
        f"{sun}{cloud_html}{drop_html}"
        f'<div class="plants">{plants}</div>'
        f'<div class="ground">{ground}</div></div>'
    )


def describe(v):
    t, r, ph = v["temperature"], v["rainfall"], v["ph"]
    temp = "cool" if t < 15 else "mild" if t < 25 else "warm" if t < 33 else "hot"
    wet = "dry" if r < 60 else "moderately wet" if r < 150 else "very wet"
    soil = "acidic" if ph < 6.0 else "near-neutral" if ph <= 7.5 else "alkaline"
    return f"A {temp}, {wet} field with {soil} soil."


def ph_bar(ph):
    left = max(0.0, min(100.0, ph / 14 * 100))
    return (
        f'<div class="phbar"><span class="pin" style="left:calc({left:.1f}% - 2px)"></span></div>'
        f'<p class="hint">Soil pH {ph:.1f} on a scale of 0 to 14</p>'
    )


def radar(v):
    labels = ["Nitrogen", "Phosphorus", "Potassium", "Temperature", "Humidity", "Rainfall"]
    keys = ["N", "P", "K", "temperature", "humidity", "rainfall"]
    ratios = [
        round(min(1.0, v[k] / FIELDS[k]["hi"]) * 100, 1) for k in keys
    ]
    t = THEMES[st.session_state["theme"]]
    fig = go.Figure(
        go.Scatterpolar(
            r=ratios + ratios[:1],
            theta=labels + labels[:1],
            fill="toself",
            line=dict(color=t["primary"], width=2),
            fillcolor="rgba(95,200,130,0.28)",
            hovertemplate="%{theta}: %{r}% of range<extra></extra>",
        )
    )
    fig.update_layout(
        polar=dict(
            bgcolor="rgba(0,0,0,0)",
            radialaxis=dict(range=[0, 100], showticklabels=False, gridcolor=t["line"]),
            angularaxis=dict(gridcolor=t["line"], tickfont=dict(color=t["ink"])),
        ),
        showlegend=False,
        margin=dict(l=30, r=30, t=10, b=10),
        height=290,
        paper_bgcolor="rgba(0,0,0,0)",
    )
    return fig


def confidence_gauge(value):
    t = THEMES[st.session_state["theme"]]
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=value,
            number=dict(suffix="%", font=dict(color=t["ink"])),
            gauge=dict(
                axis=dict(range=[0, 100], tickcolor=t["muted"]),
                bar=dict(color=t["primary"]),
                bgcolor=t["line"],
                steps=[dict(range=[0, 60], color="rgba(242,168,29,0.35)")],
            ),
        )
    )
    fig.update_layout(height=230, margin=dict(l=20, r=20, t=20, b=0), paper_bgcolor="rgba(0,0,0,0)")
    return fig


def nudge(key, direction):
    f = FIELDS[key]
    value = float(st.session_state[key]) + direction * f["step"]
    st.session_state[key] = round(max(f["lo"], min(f["hi"], value)), 2)


def slider_row(key, label):
    """Drag the slider, or press - and + to change it one step at a time."""
    f = FIELDS[key]
    minus, middle, plus = st.columns([1, 9, 1], vertical_alignment="bottom")
    minus.button("−", key=f"minus_{key}", on_click=nudge, args=(key, -1),
                 use_container_width=True, help=f"Decrease by {f['step']:g}")
    with middle:
        st.slider(label, f["lo"], f["hi"], step=f["step"], key=key)
    plus.button("+", key=f"plus_{key}", on_click=nudge, args=(key, 1),
                use_container_width=True, help=f"Increase by {f['step']:g}")


def predict(payload):
    """Same API contract as before. Returns (result_dict, error_message)."""
    try:
        response = requests.post(API_URL, json=payload, timeout=15)
    except requests.exceptions.RequestException as e:
        return None, f"Backend connection failed: {e}"
    if response.status_code != 200:
        return None, f"API Error: {response.text}"
    return response.json(), None


# ---------------------------------
# 6. SIDEBAR
# ---------------------------------

st.sidebar.title("🌱 Crop AI")
st.sidebar.write("Smart Agriculture System")

st.sidebar.selectbox("Theme", list(THEMES), key="theme")
inject_theme(st.session_state["theme"])

page = st.sidebar.radio(
    "Navigation",
    ["Home", "Crop Prediction", "What-if Lab", "About Model"],
    key="page",
)

st.sidebar.divider()
st.sidebar.info("AI-powered crop recommendation using Machine Learning.")

if st.sidebar.button("Test backend connection", use_container_width=True):
    started = time.time()
    _, err = predict(current_values())
    if err:
        st.sidebar.error(err)
    else:
        st.sidebar.success(f"Backend online ({(time.time() - started) * 1000:.0f} ms)")


# ---------------------------------
# 7. HOME PAGE
# ---------------------------------

if page == "Home":
    left, right = st.columns([1.1, 1], gap="large")

    with left:
        st.markdown('<div class="hero-title">Know what to plant before you plant it</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="hero-sub">Enter your soil nutrients and local weather. '
            "Crop AI recommends the crop that suits them best.</div>",
            unsafe_allow_html=True,
        )
        st.write("Pick a starter field to see how the model responds:")
        cols = st.columns(3)
        for i, name in enumerate(PRESETS):
            cols[i % 3].button(
                name, key=f"home_{name}", on_click=start_with_preset, args=(name,), use_container_width=True
            )

    with right:
        st.markdown(scene_html(current_values()), unsafe_allow_html=True)
        st.markdown(f'<div class="summary">{describe(current_values())}</div>', unsafe_allow_html=True)

    st.write("")
    c1, c2, c3 = st.columns(3)
    c1.metric("ML Algorithm", "Random Forest")
    c2.metric("Input Parameters", "7")
    c3.metric("Prediction Type", "Crop Selection")


# ---------------------------------
# 8. CROP PREDICTION PAGE
# ---------------------------------

elif page == "Crop Prediction":
    st.title("🌾 Crop Recommendation")
    st.write("Move the sliders. The field on the right changes as you go.")

    preset_cols = st.columns(len(PRESETS))
    for col, name in zip(preset_cols, PRESETS):
        col.button(name, key=f"pred_{name}", on_click=apply_preset, args=(name,), use_container_width=True)

    inputs, preview = st.columns([1, 1], gap="large")

    with inputs:
        st.markdown('<div class="panel"><h4>🌱 Soil</h4><p class="hint">Nutrients in kg/ha and acidity</p></div>', unsafe_allow_html=True)
        for key in ["N", "P", "K", "ph"]:
            slider_row(key, FIELDS[key]["label"])

        st.markdown('<div class="panel"><h4>🌤️ Weather</h4><p class="hint">Typical conditions for the growing season</p></div>', unsafe_allow_html=True)
        for key in ["temperature", "humidity", "rainfall"]:
            f = FIELDS[key]
            slider_row(key, f"{f['label']} ({f['unit']})")

    v = current_values()

    with preview:
        st.markdown(scene_html(v), unsafe_allow_html=True)
        st.markdown(
            f'<div class="caption">{v["temperature"]:.1f} °C, {v["humidity"]:.0f}% humidity, {v["rainfall"]:.0f} mm rain. '
            "Soil strip shows the N, P and K balance.</div>",
            unsafe_allow_html=True,
        )
        st.markdown(f'<div class="summary">{describe(v)}</div>', unsafe_allow_html=True)
        st.markdown(ph_bar(v["ph"]), unsafe_allow_html=True)
        st.plotly_chart(radar(v), use_container_width=True, config={"displayModeBar": False})
        st.markdown('<p class="hint">The shape shows each value as a share of its slider range.</p>', unsafe_allow_html=True)

    submit = st.button("🌾 Recommend Suitable Crop", use_container_width=True, type="primary")

    if submit:
        with st.spinner("Analyzing soil and weather conditions..."):
            result, err = predict(v)
        if err:
            st.error(err)
        else:
            crop = result["recommended_crop"]
            confidence = result.get("confidence_score")
            st.session_state["last"] = dict(
                crop=crop,
                confidence=None if confidence is None else float(confidence),
                algorithm=result.get("algorithm", "Random Forest"),
                inputs=dict(v),
            )
            st.session_state["history"].append(
                dict(
                    time=time.strftime("%H:%M:%S"),
                    crop=crop,
                    confidence=None if confidence is None else float(confidence),
                    **{k: v[k] for k in FIELDS},
                )
            )
            if confidence is not None and float(confidence) >= 90:
                st.balloons()

    last = st.session_state["last"]
    if last:
        st.divider()
        st.subheader("🎯 Prediction Results")
        if last["inputs"] != v:
            st.markdown(
                '<div class="note">You changed the sliders after this result. Press the button again to refresh it.</div>',
                unsafe_allow_html=True,
            )

        emoji = CROP_EMOJI.get(str(last["crop"]).lower(), "🌾")
        res_col, gauge_col = st.columns([1.2, 1], gap="large")
        with res_col:
            st.markdown(
                f'<div class="result"><p class="small">Recommended crop</p>'
                f'<div class="crop">{emoji} {str(last["crop"]).upper()}</div></div>',
                unsafe_allow_html=True,
            )
            st.write("")
            st.metric("ML Algorithm", last["algorithm"])
        with gauge_col:
            if last["confidence"] is not None:
                st.markdown("**Prediction confidence**")
                st.plotly_chart(
                    confidence_gauge(max(0.0, min(100.0, last["confidence"]))),
                    use_container_width=True,
                    config={"displayModeBar": False},
                )

        if last["confidence"] is not None and last["confidence"] < 60:
            st.markdown(
                '<div class="note"><b>The model is not very sure here.</b> '
                "Open the What-if Lab to see whether a small change flips the answer "
                "before you rely on this recommendation.</div>",
                unsafe_allow_html=True,
            )
        else:
            st.success("Crop recommendation generated successfully!")

    if st.session_state["history"]:
        with st.expander(f"Your predictions this session ({len(st.session_state['history'])})"):
            hist = pd.DataFrame(st.session_state["history"])
            st.dataframe(hist, use_container_width=True, hide_index=True)
            st.download_button(
                "Download as CSV",
                hist.to_csv(index=False).encode("utf-8"),
                file_name="crop_predictions.csv",
                mime="text/csv",
            )


# ---------------------------------
# 9. WHAT-IF LAB
# ---------------------------------

elif page == "What-if Lab":
    st.title("🧪 What-if Lab")
    st.write(
        "Pick one factor and vary it while everything else stays as set on the Crop Prediction page. "
        "You will see where the recommendation changes and how confident the model is along the way."
    )

    base = current_values()
    param = st.selectbox(
        "Factor to vary",
        list(FIELDS),
        format_func=lambda k: FIELDS[k]["label"],
    )
    f = FIELDS[param]
    span = f["hi"] - f["lo"]
    default_range = (
        max(f["lo"], round(base[param] - span * 0.3, 1)),
        min(f["hi"], round(base[param] + span * 0.3, 1)),
    )
    lo, hi = st.slider(
        f"Range for {f['label']}", f["lo"], f["hi"], value=default_range, step=f["step"]
    )
    steps = st.slider("Number of test points", 5, 11, 7)

    if st.button("Run sweep", use_container_width=True, type="primary"):
        points = [lo + (hi - lo) * i / (steps - 1) for i in range(steps)]
        rows = []
        failed = None
        with st.spinner(f"Asking the model about {steps} scenarios..."):
            for p in points:
                payload = dict(base)
                payload[param] = round(p, 2)
                result, err = predict(payload)
                if err:
                    failed = err
                    break
                conf = result.get("confidence_score")
                rows.append(
                    dict(value=round(p, 2), crop=result["recommended_crop"], confidence=None if conf is None else float(conf))
                )
        if failed:
            st.error(failed)
        else:
            st.session_state["sweep"] = dict(param=param, rows=rows)

    sweep = st.session_state["sweep"]
    if sweep:
        df = pd.DataFrame(sweep["rows"])
        label = FIELDS[sweep["param"]]["label"]
        changes = int((df["crop"] != df["crop"].shift()).sum() - 1)

        if changes == 0:
            st.success(f"Stable: the model recommends {df['crop'].iloc[0]} across this whole range.")
        else:
            st.warning(f"The recommendation changes {changes} time(s) across this range of {label}.")

        chips = "".join(
            f'<span class="chip">{r["value"]:g} → {CROP_EMOJI.get(str(r["crop"]).lower(), "🌾")} {r["crop"]}</span>'
            for r in sweep["rows"]
        )
        st.markdown(chips, unsafe_allow_html=True)

        if df["confidence"].notna().any():
            t = THEMES[st.session_state["theme"]]
            fig = go.Figure(
                go.Bar(
                    x=df["value"].astype(str),
                    y=df["confidence"],
                    text=df["crop"],
                    textposition="outside",
                    marker_color=t["primary"],
                    hovertemplate=f"{label}: %{{x}}<br>%{{text}}: %{{y}}%<extra></extra>",
                )
            )
            fig.update_layout(
                yaxis=dict(range=[0, 115], title="Confidence (%)", gridcolor=t["line"], color=t["ink"]),
                xaxis=dict(title=label, color=t["ink"]),
                height=360,
                margin=dict(l=10, r=10, t=20, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        st.dataframe(df, use_container_width=True, hide_index=True)


# ---------------------------------
# 10. ABOUT MODEL PAGE
# ---------------------------------

elif page == "About Model":
    st.title("🤖 About the Machine Learning Model")

    st.write(
        """
        This project uses a Random Forest Classifier
        to recommend suitable crops.

        The model was trained using agricultural
        soil and weather parameters.
        """
    )

    st.subheader("Input Features")
    cols = st.columns(2)
    names = [
        "Nitrogen (N)", "Phosphorus (P)", "Potassium (K)", "Temperature",
        "Humidity", "Soil pH", "Rainfall",
    ]
    for i, feature in enumerate(names):
        cols[i % 2].markdown(f'<span class="chip">✔️ {feature}</span>', unsafe_allow_html=True)

    st.divider()
    st.subheader("Model Information")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Algorithm", "Random Forest")
    m2.metric("Model file", "crop_model.pkl")
    m3.metric("Backend", "FastAPI")
    m4.metric("Frontend", "Streamlit")
