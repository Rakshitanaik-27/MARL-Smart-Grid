"""Control-room colour palette, CSS and Plotly template."""
import plotly.graph_objects as go
import plotly.io as pio

C = {
    "bg": "#06111f", "panel": "#0b1b31", "panel2": "#102441", "border": "#1c3a63",
    "text": "#dbe7f5", "muted": "#7f97b5", "cyan": "#22d3ee", "blue": "#60a5fa",
    "green": "#22c55e", "amber": "#f59e0b", "red": "#ef4444",
    "solar": "#fbbf24", "load": "#60a5fa", "charge": "#a78bfa", "discharge": "#2dd4bf",
    "p2p": "#22c55e", "import": "#f87171", "export": "#22d3ee", "loss": "#94a3b8",
}

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&display=swap');
html, body, [class*="css"], .stApp {{ font-family: 'Inter', sans-serif; }}
.stApp {{ background: radial-gradient(ellipse at top, #0a1d36 0%, {C['bg']} 60%); }}
section[data-testid="stSidebar"] {{ background: #081628; border-right: 1px solid {C['border']}; }}
h1, h2, h3 {{ color: {C['text']}; letter-spacing: .2px; }}
.block-container {{ padding-top: 1.6rem; max-width: 1500px; }}
.kpi {{ background: linear-gradient(180deg, {C['panel2']}, {C['panel']}); border: 1px solid {C['border']};
        border-radius: 10px; padding: 12px 14px; height: 100%; }}
.kpi .lbl {{ color: {C['muted']}; font-size: 11px; text-transform: uppercase; letter-spacing: 1px; }}
.kpi .val {{ color: {C['text']}; font-size: 19px; white-space: nowrap; font-weight: 700; font-family: 'JetBrains Mono', monospace; }}
.kpi .sub {{ color: {C['muted']}; font-size: 11.5px; }}
.hdr {{ display:flex; justify-content:space-between; align-items:center; background:{C['panel']};
        border:1px solid {C['border']}; border-radius:10px; padding:10px 16px; margin-bottom:12px; }}
.hdr .title {{ font-size: 20px; font-weight: 700; color: {C['text']}; }}
.hdr .meta {{ font-family: 'JetBrains Mono', monospace; color: {C['cyan']}; font-size: 13px; }}
.pill {{ display:inline-block; padding:2px 9px; border-radius: 20px; font-size: 11px; font-weight:600;
         border:1px solid; margin-right:6px; }}
.mono {{ font-family: 'JetBrains Mono', monospace; font-size: 12.5px; }}
.receipt {{ background:#081a2f; border:1px dashed {C['green']}; border-radius:8px; padding:12px 14px;
            font-family:'JetBrains Mono', monospace; font-size:12.5px; color:{C['text']}; }}
.blk {{ background:{C['panel']}; border:1px solid {C['border']}; border-left:4px solid {C['cyan']};
        border-radius:8px; padding:10px 12px; font-family:'JetBrains Mono', monospace; font-size:12px; }}
.blk.bad {{ border-left-color:{C['red']}; }}
.note {{ background:#0b1f38; border-left:3px solid {C['amber']}; padding:8px 12px; border-radius:6px;
         color:{C['text']}; font-size:13px; }}
div[data-testid="stMetricValue"] {{ font-family: 'JetBrains Mono', monospace; }}
</style>
"""


def kpi(label, value, sub="", color=None):
    col = f"color:{color};" if color else ""
    return (f'<div class="kpi"><div class="lbl">{label}</div>'
            f'<div class="val" style="{col}">{value}</div><div class="sub">{sub}</div></div>')


def pill(text, color):
    return f'<span class="pill" style="color:{color};border-color:{color}">{text}</span>'


def register_plotly():
    t = go.layout.Template()
    t.layout = go.Layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(11,27,49,0.6)",
        font=dict(color=C["text"], family="Inter, sans-serif", size=12),
        xaxis=dict(gridcolor="#173153", zerolinecolor="#22416b", linecolor="#22416b"),
        yaxis=dict(gridcolor="#173153", zerolinecolor="#22416b", linecolor="#22416b"),
        legend=dict(bgcolor="rgba(0,0,0,0)", orientation="h", y=-0.28),
        margin=dict(l=50, r=20, t=40, b=40),
        colorway=[C["cyan"], C["solar"], C["green"], C["charge"], C["red"], C["blue"], C["amber"]],
    )
    pio.templates["controlroom"] = t
    pio.templates.default = "controlroom"
