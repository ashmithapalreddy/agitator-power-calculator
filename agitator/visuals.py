"""2D and 3D views. Geometry drawings are schematic: hub, shaft and disc sizes are illustrative."""
from dataclasses import replace

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .engine import calculate

BLADE, SHAFT, TANK, BAFFLE = "#1f77b4", "#555555", "#999999", "#d62728"


def _baffles(count, width, tank_d):
    """Inner and outer (x, y) of each baffle, equally spaced and offset from the blades."""
    if not (count and width and tank_d):
        return
    for k in range(int(count)):
        th = 2 * np.pi * k / count + np.pi / 4
        radial = np.array([np.cos(th), np.sin(th)])
        yield radial * (tank_d / 2 - width), radial * tank_d / 2


def _proportions(category, D):
    R = D / 2
    disc = category == "Disc type"
    return R, 0.08 * D, (0.5 * R if disc else 0.08 * D), (0.75 * R if disc else 0)


def _blades(D, W, count, angle, category):
    """Four 3D corners of each blade."""
    R, _, inner, _ = _proportions(category, D)
    a = np.radians(angle)
    for k in range(int(count)):
        th = 2 * np.pi * k / count
        radial = np.array([np.cos(th), np.sin(th), 0])
        tangent = np.array([-np.sin(th), np.cos(th), 0])
        across = (np.cos(a) * tangent + np.sin(a) * np.array([0, 0, 1])) * W / 2
        yield np.array([radial * inner - across, radial * R - across,
                        radial * R + across, radial * inner + across])


def impeller_3d(category, D, W, blades, angle, tank_d=None, liquid_h=None,
                baffle_count=0, baffle_width=None):
    R, hub, _, disc = _proportions(category, D)
    fig = go.Figure()

    def mesh(pts, i, j, k, color, opacity=1.0, name=""):
        pts = np.asarray(pts)
        fig.add_trace(go.Mesh3d(x=pts[:, 0], y=pts[:, 1], z=pts[:, 2], i=i, j=j, k=k, color=color,
                                opacity=opacity, flatshading=True, hoverinfo="name", name=name))

    def cylinder(radius, z0, z1, color, name, opacity=1.0, m=40):
        th = np.linspace(0, 2 * np.pi, m, endpoint=False)
        ring = np.c_[radius * np.cos(th), radius * np.sin(th)]
        pts = np.vstack([np.c_[ring, np.full(m, z0)], np.c_[ring, np.full(m, z1)]])
        i, j, k = [], [], []
        for a in range(m):
            b = (a + 1) % m
            i += [a, b]
            j += [b, b + m]
            k += [a + m, a + m]
        mesh(pts, i, j, k, color, opacity, name)

    for quad in _blades(D, W, blades, angle, category):
        mesh(quad, [0, 0], [1, 2], [2, 3], BLADE, name="Blade")
    height = max(W, 0.1 * D)
    top = liquid_h * 0.8 if liquid_h else D
    cylinder(hub, -height / 2, height / 2, SHAFT, "Hub")
    cylinder(hub / 2, 0, top, SHAFT, "Shaft")
    if disc:
        cylinder(disc, -0.01 * D, 0.01 * D, TANK, "Disc")
    if tank_d and liquid_h:
        cylinder(tank_d / 2, -0.2 * liquid_h, 0.8 * liquid_h, TANK, "Tank (liquid)", 0.15)
    if liquid_h:
        lo, hi = -0.2 * liquid_h, 0.8 * liquid_h
        for a, b in _baffles(baffle_count, baffle_width, tank_d):
            mesh([[*a, lo], [*b, lo], [*b, hi], [*a, hi]], [0, 0], [1, 2], [2, 3], BAFFLE, 0.7,
                 "Baffle")
    fig.update_layout(scene_aspectmode="data", height=520, showlegend=False,
                      margin=dict(l=0, r=0, t=30, b=0), title="3D impeller view (drag to rotate)",
                      scene=dict(xaxis_title="x (m)", yaxis_title="y (m)", zaxis_title="z (m)"))
    return fig


def impeller_2d(category, D, W, blades, angle, tank_d=None, liquid_h=None,
                baffle_count=0, baffle_width=None):
    R, hub, _, disc = _proportions(category, D)
    fig = make_subplots(rows=2, cols=1, subplot_titles=("Top view", "Side view"),
                        vertical_spacing=0.1)

    def shape(x, y, row, color, fill=True):
        fig.add_trace(go.Scatter(x=x, y=y, mode="lines", line=dict(color=color, width=1.5),
                                 fill="toself" if fill else None, hoverinfo="skip"), row=row, col=1)

    def circle(r, row, color, fill):
        th = np.linspace(0, 2 * np.pi, 100)
        shape(r * np.cos(th), r * np.sin(th), row, color, fill)

    if tank_d:
        circle(tank_d / 2, 1, TANK, False)
    for a, b in _baffles(baffle_count, baffle_width, tank_d):
        shape([a[0], b[0]], [a[1], b[1]], 1, BAFFLE, False)
        if liquid_h:
            lo, hi = -0.2 * liquid_h, 0.8 * liquid_h
            # seen from the side; a baffle pointing at the viewer shows as a line
            shape([a[0], b[0], b[0], a[0], a[0]], [lo, lo, hi, hi, lo], 2, BAFFLE, False)
    if disc:
        circle(disc, 1, TANK, True)
    for quad in _blades(D, W, blades, angle, category):
        q = np.vstack([quad, quad[:1]])
        if angle > 85:          # a vertical blade is seen edge-on from above
            mid_in, mid_out = (quad[0] + quad[3]) / 2, (quad[1] + quad[2]) / 2
            shape([mid_in[0], mid_out[0]], [mid_in[1], mid_out[1]], 1, BLADE, False)
        else:
            shape(q[:, 0], q[:, 1], 1, BLADE)
        shape(q[:, 0], q[:, 2], 2, BLADE)
    circle(hub, 1, SHAFT, True)
    height = max(W, 0.1 * D)
    shape([-hub, hub, hub, -hub, -hub], np.array([-1, -1, 1, 1, -1]) * height / 2, 2, SHAFT)
    top = liquid_h * 0.8 if liquid_h else D
    shape([0, 0], [height / 2, top], 2, SHAFT, False)
    if tank_d and liquid_h:
        x, lo, hi = tank_d / 2, -0.2 * liquid_h, 0.8 * liquid_h
        shape([-x, -x, x, x], [hi, lo, lo, hi], 2, TANK, False)
    fig.add_annotation(x=0, y=-height, text=f"D = {D:g} m, W = {W:g} m, blade angle {angle:g}°",
                       showarrow=False, row=2, col=1)
    fig.update_xaxes(title_text="m")
    fig.update_yaxes(scaleanchor="x", scaleratio=1, row=1, col=1)
    fig.update_yaxes(scaleanchor="x2", scaleratio=1, row=2, col=1)
    fig.update_layout(height=850, showlegend=False, margin=dict(l=0, r=0, t=40, b=0))
    return fig


def power_grid(inp, points, size=40):
    """Power (kW) over speed and viscosity. NaN where fμ is unavailable."""
    rpm = np.linspace(max(inp.N * 0.25, 1), inp.N * 1.5, size)
    mu = np.geomspace(inp.mu / 5, inp.mu * 5, size)
    z = [[calculate(replace(inp, N=float(n), mu=float(m)), points).values.get("P_kW", np.nan)
          for n in rpm] for m in mu]
    return rpm, mu, np.array(z, dtype=float)


def surface_3d(rpm, mu, z, inp, power_kw):
    fig = go.Figure(go.Surface(x=rpm, y=mu, z=z, colorscale="Viridis", colorbar_title="kW"))
    if power_kw is not None:
        fig.add_scatter3d(x=[inp.N], y=[inp.mu], z=[power_kw], mode="markers",
                          marker=dict(size=6, color="red"), name="Current case")
    fig.update_layout(title="Power vs speed and viscosity", height=520, showlegend=False,
                      margin=dict(l=0, r=0, t=40, b=0),
                      scene=dict(xaxis_title="rpm", yaxis=dict(title="μ (Pa·s)", type="log"),
                                 zaxis_title="kW"))
    return fig


def contour_2d(rpm, mu, z, inp):
    fig = go.Figure(go.Contour(x=rpm, y=mu, z=z, colorscale="Viridis", colorbar_title="kW"))
    fig.add_scatter(x=[inp.N], y=[inp.mu], mode="markers", marker=dict(size=11, color="red"),
                    name="Current case")
    fig.update_layout(title="Power map (kW)", xaxis_title="rpm",
                      yaxis=dict(title="μ (Pa·s)", type="log"))
    return fig
