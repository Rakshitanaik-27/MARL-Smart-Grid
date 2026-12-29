"""
MARL Framework for Decentralized Energy Management in Smart Grids
Streamlit entry point.

Launch (from this folder):
    python -m streamlit run app.py

app.py only wires pages together. All logic lives in:
    core/           physics, households, P2P market, settlement, blockchain, simulation
    agents/         rule-based baselines, IQL, MAPPO
    training/       MARL training scripts (never started automatically)
    evaluation/     experiment runner producing results/*.json
    visualization/  digital twin SVG, charts, theme
    views/          the dashboard pages
"""
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import streamlit as st  # noqa: E402

from views.state import init_state, sidebar_controls  # noqa: E402
from visualization.theme import CSS, register_plotly  # noqa: E402

st.set_page_config(page_title="MARL Smart Grid Control Centre", page_icon="⚡", layout="wide",
                   initial_sidebar_state="expanded")
st.markdown(CSS, unsafe_allow_html=True)
register_plotly()
init_state()

V = os.path.join(ROOT, "views")
pages = {
    "Operations": [
        st.Page(os.path.join(V, "p1_control_centre.py"), title="Smart Grid Control Centre", icon="🏭", default=True),
        st.Page(os.path.join(V, "p2_digital_twin.py"), title="Digital Twin", icon="🏘️"),
        st.Page(os.path.join(V, "p3_households.py"), title="Household Monitoring", icon="🏠"),
        st.Page(os.path.join(V, "p4_marketplace.py"), title="P2P Energy Marketplace", icon="🔁"),
        st.Page(os.path.join(V, "p5_blockchain.py"), title="Blockchain Security", icon="🔗"),
        st.Page(os.path.join(V, "p6_agents.py"), title="MARL Agent Monitoring", icon="🤖"),
    ],
    "Engineering": [
        st.Page(os.path.join(V, "p7_simulation_control.py"), title="Simulation Control", icon="🎛️"),
        st.Page(os.path.join(V, "p8_analytics.py"), title="Research Analytics", icon="📊"),
        st.Page(os.path.join(V, "p9_architecture.py"), title="System Architecture", icon="🧩"),
    ],
}
nav = st.navigation(pages)
sidebar_controls()
nav.run()
