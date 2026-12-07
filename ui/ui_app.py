from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="NAJDA | Emergency Response Simulator",
    page_icon="🏥",
    layout="wide",
)

NAVY = "#142D4E"
BLUE = "#2678D9"
TEAL = "#20A88A"
RED = "#E5484D"
ORANGE = "#F59E0B"
GREEN = "#20A879"

st.markdown(
    """
    <style>
    .stApp { background: #F3F6FA; color: #172B4D; }
    [data-testid="stSidebar"] { background: #142D4E; }
    [data-testid="stSidebar"] * { color: #F4F8FE; }
    .brand { font-size: 25px; font-weight: 800; letter-spacing: 2px; padding: 8px 0 18px; }
    .subbrand { color: #C5D5E7; font-size: 10px; letter-spacing: 1px; }
    .page-title { font-size: 27px; font-weight: 800; color: #142D4E; margin-bottom: 2px; }
    .page-subtitle { color: #718096; font-size: 13px; margin-bottom: 18px; }
    .notice { background: #FFF8E8; color: #805600; border: 1px solid #F8E5B5;
              border-radius: 9px; padding: 10px 13px; margin-bottom: 14px; font-size: 12px; }
    .panel { background: white; border: 1px solid #E6ECF3; border-radius: 13px;
             padding: 16px; margin-bottom: 13px; }
    .panel-title { color: #142D4E; font-weight: 800; margin-bottom: 10px; }
    div[data-testid="stMetric"] { background: white; border: 1px solid #E6ECF3;
                                  padding: 12px; border-radius: 12px; }
    div.stButton > button { border-radius: 9px; font-weight: 700; }
    footer { visibility: hidden; }
    </style>
    """,
    unsafe_allow_html=True,
)

# Synthetic placeholders for the UI prototype. Replace with actual SimPy outputs later.
HOSPITALS = pd.DataFrame(
    [
        {"Hospital": "Al-Noor Hospital", "Capacity": 40, "Busy staff": 22, "Available beds": 18, "Queue": 6, "Status": "Normal", "Travel time (min)": 6},
        {"Hospital": "El-Rahma Hospital", "Capacity": 50, "Busy staff": 40, "Available beds": 10, "Queue": 8, "Status": "Busy", "Travel time (min)": 11},
        {"Hospital": "Dar Al-Salam Hospital", "Capacity": 60, "Busy staff": 60, "Available beds": 0, "Queue": 12, "Status": "Full", "Travel time (min)": 16},
    ]
)

def heading(title: str, subtitle: str) -> None:
    st.markdown(f'<div class="page-title">{title}</div><div class="page-subtitle">{subtitle}</div>', unsafe_allow_html=True)

def demo_notice(message: str = "Preview mode: all displayed figures and locations are synthetic demonstration data.") -> None:
    st.markdown(f'<div class="notice">{message}</div>', unsafe_allow_html=True)

def command_center() -> None:
    heading("Command Center", "Network overview and emergency activity")
    demo_notice()
    cols = st.columns(4)
    metrics = [
        ("Active incidents", "1", "Synthetic scenario"),
        ("Available ambulances", "8", "Demo fleet status"),
        ("Patients in transit", "12", "Illustrative count"),
        ("Hospitals at capacity", "1", "Demo network"),
    ]
    for col, (label, value, help_text) in zip(cols, metrics):
        col.metric(label, value, help=help_text)

    left, right = st.columns([1, 1.15])
    with left:
        st.markdown('<div class="panel"><div class="panel-title">Patient Priority Mix</div>', unsafe_allow_html=True)
        data = pd.DataFrame({"Priority": ["High", "Medium", "Low"], "Cases": [4, 5, 3]})
        fig = px.pie(data, names="Priority", values="Cases", hole=0.62,
                     color="Priority",
                     color_discrete_map={"High": RED, "Medium": ORANGE, "Low": GREEN})
        fig.update_layout(height=270, margin=dict(t=5, b=5, l=5, r=5), legend_title=None)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
        st.markdown("</div>", unsafe_allow_html=True)
    with right:
        st.markdown('<div class="panel"><div class="panel-title">Event Feed</div>', unsafe_allow_html=True)
        events = pd.DataFrame(
            [
                ("00:42", "New incident reported", "High"),
                ("00:40", "Ambulance 03 dispatched", "In progress"),
                ("00:38", "Patient arrived at Al-Noor", "Completed"),
                ("00:35", "Ambulance 01 returned to base", "Completed"),
                ("00:31", "El-Rahma capacity updated", "Information"),
            ],
            columns=["Time", "Event", "Status"],
        )
        st.dataframe(events, hide_index=True, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div class="panel"><div class="panel-title">Illustrative System Performance</div>', unsafe_allow_html=True)
    trend = pd.DataFrame(
        {"Simulation time": ["00:00", "00:10", "00:20", "00:30", "00:40", "00:50"],
         "Average waiting time": [10, 14, 21, 24, 19, 16],
         "Hospital utilization": [74, 72, 68, 70, 65, 71]}
    ).set_index("Simulation time")
    st.line_chart(trend, use_container_width=True)
    st.markdown("</div>", unsafe_allow_html=True)

def operations_map() -> None:
    heading("Live Operations Map", "Ambulance routes and hospital availability")
    demo_notice("Schematic map only — it does not show real locations, roads, or ambulance positions.")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[1, 2, 3], y=[2, 1, 2], mode="lines",
                             line=dict(color="#B8C7D9", width=8), name="Schematic route"))
    fig.add_trace(go.Scatter(x=[1, 2, 3], y=[2, 1, 2], mode="markers+text",
                             marker=dict(size=[28, 28, 28], color=[GREEN, ORANGE, RED]),
                             text=["Hospital A", "Hospital B", "Hospital C"],
                             textposition="bottom center", name="Hospitals"))
    fig.add_trace(go.Scatter(x=[2], y=[3], mode="markers+text",
                             marker=dict(size=24, color=BLUE, symbol="star"),
                             text=["Incident"], textposition="top center", name="Incident"))
    fig.update_layout(height=470, margin=dict(t=20, b=20, l=10, r=10),
                      xaxis=dict(visible=False), yaxis=dict(visible=False),
                      plot_bgcolor="#F7FAFD", paper_bgcolor="white")
    left, right = st.columns([2, 1])
    with left:
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    with right:
        hospital = st.selectbox("Hospital details", HOSPITALS["Hospital"].tolist())
        row = HOSPITALS.loc[HOSPITALS["Hospital"] == hospital].iloc[0]
        st.metric("Available beds", int(row["Available beds"]))
        st.metric("Waiting queue", int(row["Queue"]))
        st.metric("Estimated travel time", f'{int(row["Travel time (min)"])} min')
        st.write(f"**Status:** {row['Status']}")

def hospital_network() -> None:
    heading("Hospital Network", "Capacity, queues and resource availability")
    demo_notice("Hospital names and resource figures are fictional placeholders for the academic model.")
    st.dataframe(HOSPITALS, hide_index=True, use_container_width=True)
    chart_data = HOSPITALS[["Hospital", "Busy staff", "Capacity"]].copy()
    chart_data["Utilization (%)"] = chart_data["Busy staff"] / chart_data["Capacity"] * 100
    st.subheader("Illustrative hospital utilization")
    fig = px.bar(chart_data, x="Hospital", y="Utilization (%)", color="Utilization (%)",
                 range_y=[0, 110], text=chart_data["Utilization (%)"].map(lambda value: f"{value:.0f}%"))
    fig.update_layout(height=330, coloraxis_showscale=False, margin=dict(t=20, b=10))
    st.plotly_chart(fig, use_container_width=True)

def simulation_results() -> None:
    heading("Simulation & Results", "Configure a scenario and compare allocation policies")
    demo_notice("Preview controls only: this page does not run the SimPy engine yet.")
    left, middle, right = st.columns([1, 1, 1.5])
    with left:
        volume = st.selectbox("Incident volume", ["Low", "Medium", "High", "Extreme"], index=2)
        ambulances = st.slider("Ambulance count", 2, 20, 10)
        duration = st.selectbox("Simulation duration", ["2 hours", "4 hours", "8 hours"])
        seed = st.number_input("Random seed", min_value=1, max_value=99999, value=42)
    with middle:
        strategy = st.radio("Allocation strategy", ["Nearest", "Least Loaded", "Nearest Capable"])
        capacity = st.selectbox("Hospital capacity", ["Limited", "Standard", "Expanded"], index=1)
        run_preview = st.button("Preview Scenario", type="primary", use_container_width=True)
    with right:
        st.markdown("#### Illustrative waiting-time comparison")
        comparison = pd.DataFrame(
            {"Strategy": ["Nearest", "Least Loaded", "Nearest Capable"],
             "Average wait (min)": [18.2, 15.4, 13.8]}
        )
        fig = px.bar(comparison, x="Strategy", y="Average wait (min)", color="Strategy")
        fig.update_layout(height=270, showlegend=False, margin=dict(t=10, b=10))
        st.plotly_chart(fig, use_container_width=True)

    if run_preview:
        st.session_state["preview_settings"] = {
            "volume": volume, "ambulances": ambulances, "duration": duration,
            "seed": int(seed), "strategy": strategy, "capacity": capacity,
        }
    if "preview_settings" in st.session_state:
        st.success(f"Preview settings saved: {st.session_state['preview_settings']}")

    a, b, c = st.columns(3)
    a.metric("Average waiting time", "14.7 min", help="Synthetic placeholder")
    b.metric("Response rate", "92%", help="Synthetic placeholder")
    c.metric("Network utilization", "85%", help="Synthetic placeholder")

def main() -> None:
    with st.sidebar:
        st.markdown('<div class="brand">✚ NAJDA<div class="subbrand">EMERGENCY RESPONSE SIMULATOR</div></div>', unsafe_allow_html=True)
        page = st.radio(
            "NAVIGATION",
            ["Command Center", "Live Operations Map", "Hospital Network", "Simulation & Results"],
        )
        st.caption("ACADEMIC PROJECT · UI PREVIEW")
    pages = {
        "Command Center": command_center,
        "Live Operations Map": operations_map,
        "Hospital Network": hospital_network,
        "Simulation & Results": simulation_results,
    }
    pages[page]()

if __name__ == "__main__":
    main()
