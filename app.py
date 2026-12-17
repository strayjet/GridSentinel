"""GridSentinel dashboard. Presentation only: all physics lives in src/."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.contingency import run_n1, run_scenario
from src.network import six_bus_network
from src.power_flow import Status
from src.recommendations import recommend

BLUE, AMBER, RED, GREY, TEXT = "#6aa6e0", "#f0b23e", "#ef5b52", "#62718a", "#dbe6f5"
# One-line diagram positions: generator buses on top, load buses below.
POS = {1: (0, 1), 2: (1.5, 1), 3: (3, 1), 4: (0, 0), 5: (1.5, 0), 6: (3, 0)}
DEFAULTS = {"lines": [], "gens": [], "increase": 0, "where": "All loads"}

st.set_page_config(page_title="GridSentinel", page_icon="⚡", layout="wide")
st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow:wght@400;500;700&display=swap');
.stApp {background-color:#08111f; background-image:
 linear-gradient(rgba(106,166,224,.06) 1px, transparent 1px),
 linear-gradient(90deg, rgba(106,166,224,.06) 1px, transparent 1px);
 background-size:32px 32px;}
.stApp, .stApp p, .stApp h1, .stApp h2, .stApp h3 {font-family:'Barlow',sans-serif;}
[data-testid="stMetric"] {background:#0f1c31; border:1px solid #24385a;
 border-radius:4px; padding:10px 14px;}
.bar {display:flex; flex-wrap:wrap; justify-content:space-between; align-items:center;
 gap:12px; border-bottom:2px solid #24385a; padding-bottom:12px;}
.kpis {display:grid; grid-template-columns:repeat(auto-fit,minmax(140px,1fr)); gap:8px; margin-bottom:12px;}
.kpis div {background:#0f1c31; border:1px solid #24385a; border-radius:4px; padding:8px 12px; color:#b4c2d8;}
.kpis b {display:block; font-size:1.6rem; color:#dbe6f5;}
[data-testid="stCaptionContainer"] p, [data-testid="stCaptionContainer"] {color:#a9b8d0 !important; opacity:1;}
.bar h1 {margin:0; padding:0;}
.state {border:2px solid; border-radius:4px; padding:6px 16px; font-weight:700;}
</style>""", unsafe_allow_html=True)


DEMO_LINE = "L1-4"
STEPS = ["Healthy baseline", "Trip a line", "Find overloads and severity",
         "Intervene", "Reset and compare"]


def go_to(step) -> None:
    """Move the guided demo; the demo owns the scenario controls while active."""
    reset()
    st.session_state["step"] = step
    if step in (1, 2, 3):
        st.session_state["lines"] = [DEMO_LINE]


def demo_panel(step: int, base, ranked, case, rec) -> None:
    with st.container(border=True):
        st.subheader(f"Demo {step + 1} of {len(STEPS)}: {STEPS[step]}")
        flow = case.flow
        if step == 0:
            st.write(f"All lines are in service and the busiest is at "
                     f"{case.max_loading_pct:.1f}% of its rating.")
        elif step == 1:
            moved = max(flow.flows_mw, key=lambda n: abs(flow.flows_mw[n] - base.flow.flows_mw[n]))
            st.write(f"Line {DEMO_LINE} is out. Power takes other paths: {moved} goes from "
                     f"{base.flow.flows_mw[moved]:.1f} to {flow.flows_mw[moved]:.1f} MW.")
        elif step == 2:
            rank = [c.name for c in ranked].index(case.name) + 1
            for text in rec.warnings:
                st.write("- " + text)
            st.write(f"Severity rank {rank} of {len(ranked)} single outages, with "
                     f"{case.excess_mw:.1f} MW of total flow above ratings.")
        elif step == 3:
            for text in rec.actions:
                st.write("- " + text)
            st.caption("Open the Grid tab and switch on the after-actions view.")
        else:
            outage = run_scenario(base.network, line_outages=[DEMO_LINE])
            fixed = recommend(outage).after
            st.write("The controls are back to baseline. Loading (%) at each stage:")
            st.dataframe(pd.DataFrame({"Baseline": base.flow.loading_pct,
                                       "After outage": outage.flow.loading_pct,
                                       "After actions": fixed.loading_pct}).round(1),
                         width="stretch")
        back, forward, leave = st.columns(3)
        back.button("Back", on_click=go_to, args=(step - 1,), disabled=step == 0, width="stretch")
        forward.button("Next", on_click=go_to, args=(step + 1,), type="primary",
                       disabled=step == len(STEPS) - 1, width="stretch")
        leave.button("Exit demo", on_click=go_to, args=(None,), width="stretch")


def reset() -> None:
    st.session_state.update({k: (v.copy() if isinstance(v, list) else v)
                             for k, v in DEFAULTS.items()})


@st.cache_resource
def baseline():
    net = six_bus_network()
    return net, run_scenario(net), run_n1(net)


def operating_state(case) -> tuple[str, str]:
    flow = case.flow
    if flow.status == Status.ISLANDED:
        return "Islanded", RED
    if flow.status == Status.GENERATION_DEFICIT:
        return "Generation deficit", RED
    if flow.status != Status.OK:
        return "Solver error", RED
    if flow.overloaded_lines:
        return "Overloaded", RED
    if flow.warning_lines:
        return "Secure, with warnings", AMBER
    return "Secure", BLUE


def style(fig: go.Figure, height: int) -> go.Figure:
    fig.update_layout(height=height, paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(15,28,49,.6)", font=dict(color=TEXT, family="Barlow"),
                      margin=dict(l=10, r=10, t=30, b=10), legend=dict(orientation="h"))
    return fig


def show(fig: go.Figure, key: str) -> None:
    st.plotly_chart(fig, width="stretch", key=key, theme=None,
                    config={"displayModeBar": False})


def topology(net, flow, ref) -> go.Figure:
    fig = go.Figure()
    for ln in net.lines:
        (x0, y0), (x1, y1) = POS[ln.from_bus], POS[ln.to_bus]
        pct = flow.loading_pct.get(ln.name)
        color, width, dash, label = BLUE, 3, "solid", ""
        if not ln.in_service:
            color, dash, label = GREY, "dash", "out"
        elif pct is None:
            color, label = GREY, ""
        else:
            label = f"{abs(flow.flows_mw[ln.name]):.1f} MW<br>{pct:.1f}%"
            if ln.name in flow.overloaded_lines:
                color, width, label = RED, 7, "⚠ " + label
            elif ln.name in flow.warning_lines:
                color, width, dash = AMBER, 5, "dashdot"
        fig.add_scatter(x=[x0, x1], y=[y0, y1], mode="lines", hoverinfo="skip",
                        line=dict(color=color, width=width, dash=dash))
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        fig.add_scatter(x=[mx], y=[my], mode="markers", marker=dict(size=18, opacity=0),
                        hovertext=f"<b>{ln.name}</b><br>Rating {ln.rating_mw:.0f} MW<br>{label or 'no flow'}"
                                  f"<br>Baseline flow {ref.flows_mw[ln.name]:.1f} MW",
                        hoverinfo="text")
        if label:
            fig.add_annotation(x=mx, y=my, text=label, showarrow=False,
                               bgcolor="#08111f", font=dict(color=color, size=11))
        if pct is not None and abs(flow.flows_mw[ln.name]) > 1e-6:
            a, b = (.66, .74) if flow.flows_mw[ln.name] > 0 else (.34, .26)
            fig.add_annotation(x=x0 + b * (x1 - x0), y=y0 + b * (y1 - y0),
                               ax=x0 + a * (x1 - x0), ay=y0 + a * (y1 - y0),
                               xref="x", yref="y", axref="x", ayref="y", text="",
                               showarrow=True, arrowhead=2, arrowcolor=color, arrowwidth=2)
    for bus, (x, y) in POS.items():
        fig.add_shape(type="line", x0=x - .2, x1=x + .2, y0=y, y1=y,
                      line=dict(color=TEXT, width=7))
        side = 1 if y else -1
        parts = [(f"{g.name} {g.p_mw:.0f} MW" if g.in_service else f"{g.name} offline",
                  "circle" if g.in_service else "x", BLUE if g.in_service else RED)
                 for g in net.generators if g.bus == bus]
        parts += [(f"Load {d.p_mw:.0f} MW", "triangle-down", TEXT)
                  for d in net.loads if d.bus == bus]
        for text, symbol, color in parts:
            fig.add_scatter(x=[x], y=[y + side * .2], mode="markers+text", text=[text],
                            textposition="top center" if y else "bottom center",
                            marker=dict(symbol=symbol, size=20, color=color),
                            hoverinfo="text")
        fig.add_annotation(x=x - .2, y=y, text=f"Bus {bus}", showarrow=False, xanchor="left",
                           yshift=13 * side)
    fig.update_xaxes(visible=False, range=[-.35, 3.35])
    fig.update_yaxes(visible=False, range=[-.5, 1.5])
    return style(fig, 480).update_layout(showlegend=False, plot_bgcolor="rgba(0,0,0,0)")


def loading_chart(series: dict) -> go.Figure:
    fig = go.Figure()
    for (name, flow), color in zip(series.items(), (GREY, BLUE)):
        fig.add_bar(name=name, x=list(flow.loading_pct),
                    y=list(flow.loading_pct.values()), marker_color=color)
    fig.add_hline(y=100, line=dict(color=RED, dash="dash"), annotation_text="Rating")
    fig.update_yaxes(title="Loading (%)")
    return style(fig, 340).update_layout(barmode="group")


try:
    with st.spinner("Solving the baseline and every N-1 case..."):
        base_net, base, ranked = baseline()
    step = st.session_state.get("step")
    locked = step is not None
    with st.sidebar:
        st.header("Scenario controls")
        st.multiselect("Lines out of service", [x.name for x in base_net.lines], key="lines", disabled=locked, placeholder="None")
        st.multiselect("Generators offline", [g.name for g in base_net.generators], key="gens", disabled=locked, placeholder="None")
        st.slider("Demand increase (%)", 0, 100, key="increase", disabled=locked)
        st.selectbox("Apply increase to", ["All loads"] + [f"Bus {d.bus}" for d in base_net.loads],
                     key="where", disabled=locked)
        st.button("Reset to baseline", on_click=go_to, args=(None,), width="stretch")
        st.button("Start guided demo", on_click=go_to, args=(0,), type="primary",
                  width="stretch")
        if locked:
            st.caption("Controls are locked during the demo.")
    s = st.session_state
    case = run_scenario(
        base_net, line_outages=s.lines, generator_outages=s.gens,
        load_factor=1 + s.increase / 100,
        load_bus=None if s.where == "All loads" else int(s.where.split()[1]))
    rec = recommend(case)
except Exception as exc:  # show failures; never fall back to stale numbers
    st.error(f"Simulation failed: {exc}. Reload the page; if it persists, run the tests.")
    st.stop()

net, flow = case.network, case.flow
solved = flow.status == Status.OK
state, color = operating_state(case)
st.markdown(f"<div class='bar'><h1>GridSentinel</h1><span class='state' "
            f"style='color:{color}'>{state}</span></div>", unsafe_allow_html=True)
st.caption("Simulated data. Lossless DC active-power approximation only: no AC, voltage "
           "or short-circuit analysis. Not for operating a real grid.")

online = sum(g.in_service for g in net.generators)
metrics = [("Buses", len(net.buses)), ("Generators online", f"{online} of {len(net.generators)}"),
           ("Generation", f"{net.total_generation_mw:.1f} MW" if solved or flow.status == Status.GENERATION_DEFICIT else "n/a"),
           ("Demand", f"{net.total_load_mw:.1f} MW"),
           ("Overloaded lines", len(flow.overloaded_lines) if solved else "n/a")]
st.markdown("<div class='kpis'>" + "".join(
    f"<div>{label}<b>{value}</b></div>" for label, value in metrics) + "</div>",
    unsafe_allow_html=True)
if not solved:
    st.error(f"{flow.message} No line flows are shown because this case was not solved. Restore a line or generator, lower demand, or reset.")

if locked:
    demo_panel(step, base, ranked, case, rec)
else:
    st.button("Start guided demo: trip a line and fix it", on_click=go_to, args=(0,))
grid, power, n1, advice, compare, method = st.tabs(
    ["Grid", "Power flow", "N-1 analysis", "Recommendations", "Comparison", "Method"])

with grid:
    view_net, view_flow = net, flow
    if rec.verified and rec.after is not None and rec.network_after != net:
        if st.toggle("Show grid after recommended actions"):
            view_net, view_flow = rec.network_after, rec.after
    show(topology(view_net, view_flow, base.flow), "grid")
    st.caption("Solid blue: below 80%. Amber dash-dot: 80 to 100%. Thick red with ⚠: "
               "above rating. Grey dashed: out of service. Tap a line's midpoint for details.")
    if view_flow.flows_mw:
        rows = [{"Line": n, "State": "Overload" if n in view_flow.overloaded_lines else
                 "Warning" if n in view_flow.warning_lines else "Normal",
                 "Loading (%)": view_flow.loading_pct[n], "Flow (MW)": f,
                 "Change from baseline (MW)": f - base.flow.flows_mw[n]}
                for n, f in view_flow.flows_mw.items()]
        st.dataframe(pd.DataFrame(rows).sort_values("Loading (%)", ascending=False).round(1),
                     hide_index=True, width="stretch")

with power:
    st.dataframe(pd.DataFrame([{
        "Line": x.name, "Service": "In" if x.in_service else "Out",
        "Flow (MW)": flow.flows_mw.get(x.name), "Rating (MW)": x.rating_mw,
        "Loading (%)": flow.loading_pct.get(x.name)} for x in net.lines]).round(2),
        hide_index=True, width="stretch")
    st.caption("Positive flow runs from the first bus in the line name to the second.")
    if solved:
        show(loading_chart({"Scenario": flow} if case.name == "Base case"
                           else {"Baseline": base.flow, "Scenario": flow}), "loading")
        left, right = st.columns(2)
        left.subheader("Bus voltage angles")
        left.dataframe(pd.DataFrame({"Bus": list(flow.angles_rad),
                                     "Angle (rad)": list(flow.angles_rad.values())}).assign(
            **{"Angle (deg)": lambda t: t["Angle (rad)"] * 180 / 3.141592653589793}).round(4),
            hide_index=True, width="stretch")
        right.subheader("Power balance")
        right.metric("Generation minus demand",
                     f"{net.total_generation_mw - net.total_load_mw:.6f} MW")
        right.metric("Largest bus mismatch", f"{flow.max_mismatch_mw:.1e} MW")
        right.caption(f"Angle reference: bus {flow.slack_bus}")
        with st.expander("Show the working for one line"):
            name = st.selectbox("Line", list(flow.flows_mw))
            ln = next(x for x in net.lines if x.name == name)
            a, b = flow.angles_rad[ln.from_bus], flow.angles_rad[ln.to_bus]
            st.latex(rf"F = S_{{base}}\,\frac{{\theta_i-\theta_j}}{{x}} = {net.s_base_mva:.0f}"
                     rf"\times\frac{{({a:.5f})-({b:.5f})}}{{{ln.x_pu}}} = {flow.flows_mw[name]:.2f}\ MW")
            st.write(f"Loading is the size of this flow divided by the {ln.rating_mw:.0f} MW "
                     f"rating: {flow.loading_pct[name]:.1f}%.")

with n1:
    st.write("Each line and generator of the baseline network is removed once. Ranking: "
             "unsolved cases, then supply deficit, excess line MW and peak loading.")
    st.dataframe(pd.DataFrame([{
        "Rank": i, "Contingency": c.name, "Status": c.flow.status.value,
        "Deficit (MW)": round(c.deficit_mw, 1), "Excess (MW)": round(c.excess_mw, 1),
        "Peak loading (%)": None if c.max_loading_pct is None else round(c.max_loading_pct, 1),
        "Overloads": ", ".join(c.flow.overloaded_lines)} for i, c in enumerate(ranked, 1)]),
        hide_index=True, width="stretch")
    st.subheader("Why the top three matter")
    for c in ranked[:3]:
        with st.expander(c.name, expanded=c is ranked[0]):
            for text in recommend(c).warnings:
                st.write("- " + text)

with advice:
    st.subheader(case.name)
    for text in rec.warnings:
        st.warning(text)
    if not rec.warnings:
        st.info("No line is at or above 80% of its rating.")
    for text in rec.actions:
        st.write("- " + text)
    if rec.verified and rec.after is not None and rec.network_after != net:
        st.success("Re-solved after these actions: no line exceeds its rating.")
        show(loading_chart({"Before": flow, "After": rec.after} if solved
                           else {"After": rec.after}), "remedy")
    st.caption("Generator changes are relative to the post-event dispatch. Ignores cost, ramp "
               "rates and security against a further outage. Other equal solutions may exist.")

with compare:
    rows = [("Demand (MW)", base_net.total_load_mw, net.total_load_mw)]
    if solved:
        rows += [("Peak loading (%)", base.max_loading_pct, case.max_loading_pct),
                 ("Overloaded lines", len(base.flow.overloaded_lines), len(flow.overloaded_lines))]
    st.dataframe(pd.DataFrame(rows, columns=["Metric", "Baseline", "Scenario"]).round(1),
                 hide_index=True, width="stretch")
    if case.name == "Base case":
        st.info("Choose an outage or demand increase in the sidebar to see a change.")
    elif solved:
        change = pd.DataFrame([{
            "Line": n, "Baseline (MW)": base.flow.flows_mw[n], "Scenario (MW)": f,
            "Change (MW)": f - base.flow.flows_mw[n]} for n, f in flow.flows_mw.items()])
        top = change.loc[change["Change (MW)"].abs().idxmax()]
        st.write(f"**{case.name}.** The largest flow change on a surviving line is on "
                 f"{top['Line']}: {top['Baseline (MW)']:.1f} to {top['Scenario (MW)']:.1f} MW.")
        st.dataframe(change.round(2), hide_index=True, width="stretch")
    else:
        st.write(f"**{case.name}.** {flow.message} Flows cannot be compared.")

with method:
    st.subheader("How the flows are calculated")
    st.write("Each bus must balance: generation minus demand equals the power leaving on its "
             "lines. The DC approximation turns this into a linear system in the bus angles.")
    st.latex(r"P = B\,\theta \qquad F_{ij} = S_{base}\,(\theta_i-\theta_j)/x_{ij}")
    st.write("P is net injection in per unit on a 100 MVA base. B is built from line "
             "reactances. One reference angle is set to zero and the reduced system is solved.")
    st.subheader("What the model assumes")
    st.markdown("- Voltages are 1.0 per unit, angle differences are small and lines are lossless.\n"
                "- Lost generation is shared in proportion to spare capacity.\n"
                "- Remedies first minimise load shed, then the total change in generation.")
    st.subheader("What it cannot tell you")
    st.markdown("- Voltage levels, reactive power, losses or short-circuit currents.\n"
                "- Transient stability, protection behaviour or cascading trips.\n"
                "- Cost, ramping time, or whether a remedy survives another outage.")
