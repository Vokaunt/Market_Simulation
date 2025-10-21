from __future__ import annotations
import argparse
import os
from typing import List
import csv
try:
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
except ImportError:
    raise SystemExit("plotly is required: pip install plotly")
def load_csv(path: str):
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    return rows, reader.fieldnames
def list_actor_prefixes(fieldnames: List[str]) -> List[str]:
    actors = set()
    for fn in fieldnames:
        if ":pos" in fn:
            actors.add(fn.split(":pos")[0])
    return sorted(actors)
def main() -> None:
    ap = argparse.ArgumentParser(description="Plot MarketSim results (post-run static plots)")
    ap.add_argument("--csv", type=str, required=True, help="Path to recorder CSV produced by run_simulation.py")
    ap.add_argument("--html", type=str, default=None, help="Optional path to save HTML file")
    args = ap.parse_args()
    rows, fieldnames = load_csv(args.csv)
    if not rows:
        print("No data to plot.")
        return
    times = [r["time"] for r in rows]
    price = [float(r.get("price", 0.0)) for r in rows]
    actors = list_actor_prefixes(fieldnames)
    retail_actors = [a for a in actors if a.startswith("retail_") or a.startswith("retail")]
    if not retail_actors:
        retail_actors = actors
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.03,
                        subplot_titles=("Price", "Positions (selected actors)", "Equity (selected actors)"))
    fig.add_trace(go.Scatter(x=times, y=price, mode="lines", name="price"), row=1, col=1)
    for actor in retail_actors[:5]:
        pos = [float(r.get(f"{actor}:pos", 0.0)) for r in rows]
        eq = [float(r.get(f"{actor}:equity", 0.0)) for r in rows]
        fig.add_trace(go.Scatter(x=times, y=pos, mode="lines", name=f"{actor} pos"), row=2, col=1)
        fig.add_trace(go.Scatter(x=times, y=eq, mode="lines", name=f"{actor} equity"), row=3, col=1)
    fig.update_layout(height=900, width=1200, title_text="MarketSim Results (Static)")
    if args.html:
        fig.write_html(args.html)
        print(f"Saved HTML to: {args.html}")
    else:
        base = os.path.splitext(args.csv)[0]
        out = base + "_plot.html"
        fig.write_html(out)
        print(f"Saved HTML to: {out}")
if __name__ == "__main__":
    main()
