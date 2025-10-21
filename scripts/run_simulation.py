from __future__ import annotations
import argparse
from datetime import datetime
from marketsim.core.config import load_config
from marketsim.core.engine import build_engine_from_config
from marketsim.utils.recorder import Recorder
import os
def main() -> None:
    ap = argparse.ArgumentParser(description="Run MarketSim prototype")
    ap.add_argument("--config", type=str, default="configs\\default.toml", help="Path to TOML config")
    ap.add_argument("--realtime", action="store_true", help="Pace simulation to wall-clock time")
    ap.add_argument("--speed", type=float, default=1.0, help="Real-time speed multiplier (1.0 = realtime, 2.0 = 2x faster)")
    ap.add_argument("--from-csv", type=str, default=None, help="Path to base CSV to resume from")
    ap.add_argument("--start-step", type=int, default=None, help="Frame index to start from in base CSV (0-based)")
    ap.add_argument("--steps", type=int, default=None, help="Number of frames to run from the starting frame (default: to config end)")
    ap.add_argument("--label", type=str, default=None, help="Optional label for this run (stored in manifest)")
    args = ap.parse_args()
    cfg = load_config(args.config)
    engine = build_engine_from_config(cfg)
    recorder = Recorder()
    engine.recorder = recorder
    base_info = None
    if not args.from_csv and args.steps is not None:
        from marketsim.core.clock import SimTime
        t0 = engine.clock.start.dt
        ahead = t0 + cfg.simulation.step * int(max(0, args.steps))
        engine.clock._end = SimTime(ahead)
    if args.from_csv:
        import csv as _csv
        if not os.path.exists(args.from_csv):
            raise SystemExit(f"Base CSV not found: {args.from_csv}")
        with open(args.from_csv, "r", encoding="utf-8") as f:
            reader = _csv.DictReader(f)
            rows = list(reader)
            if not rows:
                raise SystemExit("Base CSV is empty")
        idx = args.start_step if args.start_step is not None else 0
        idx = max(0, min(len(rows) - 1, idx))
        row = rows[idx]
        accounts = {}
        for k, v in row.items():
            if ":cash" in k:
                name = k.split(":cash")[0]
                accounts.setdefault(name, {})["cash"] = float(v or 0.0)
            elif ":pos" in k:
                name = k.split(":pos")[0]
                accounts.setdefault(name, {})["position"] = float(v or 0.0)
        engine.state.accounts.clear()
        for name, acc in accounts.items():
            a = engine.state.ensure(name)
            a.cash = float(acc.get("cash", 0.0))
            a.position = float(acc.get("position", 0.0))
        try:
            venue = next(iter(engine.components.venues.values()))
            setattr(venue, "_price", float(row.get("price", 0.0)))
        except Exception:
            pass  # pass statement
        macro_z = None
        for k, v in row.items():
            if k.lower().endswith("macro:z") or k.lower() == "macro:z":
                try:
                    macro_z = float(v)
                except Exception:
                    macro_z = None
        if macro_z is not None:
            for feed in engine.components.feeds:
                if hasattr(feed, "_z"):
                    try:
                        setattr(feed, "_z", float(macro_z))
                    except Exception:
                        pass  # pass statement
        from marketsim.core.clock import SimTime
        from datetime import timedelta as _td
        t0 = datetime.fromisoformat(row.get("time"))
        engine.clock._now = SimTime(t0)
        engine.clock._start = SimTime(t0)
        if args.steps is not None:
            ahead = t0 + cfg.simulation.step * int(max(0, args.steps))
            engine.clock._end = SimTime(ahead)
        base_info = {"base_csv": os.path.abspath(args.from_csv), "start_step": idx}
    engine.run(until=engine.clock.end.dt, pace_realtime=args.realtime, speed=args.speed)
    venue = next(iter(engine.components.venues.values()))
    mark = getattr(venue, "price", 0.0)
    summary = engine.state.summary(mark)
    print("=== Simulation Summary ===")
    print(f"End time: {engine.clock.now.dt}")
    print(f"Mark price: {mark:.4f}")
    for name, stats in summary.items():
        print(f"{name}: cash={stats['cash']}, pos={stats['position']}, equity={stats['equity']}")
    os.makedirs("outputs", exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = os.path.join("outputs", f"run_{ts}.csv")
    recorder.to_csv(csv_path)
    print(f"Recorded time-series written to: {csv_path}")
    try:
        import json as _json
        manifest = {
            "csv": os.path.abspath(csv_path),
            "label": args.label or None,
            "created": datetime.now().isoformat(),
            "config_path": os.path.abspath(args.config) if args.config else None,
            "simulation": {
                "start_time": cfg.simulation.start_time.isoformat(),
                "end_time": cfg.simulation.end_time.isoformat(),
                "step_seconds": int(cfg.simulation.step.total_seconds()),
                "seed": cfg.simulation.seed,
                "total_supply": cfg.simulation.total_supply,
                "holders_count": cfg.simulation.holders_count,
                "holders_cash": cfg.simulation.holders_cash,
                "holders_seed": cfg.simulation.holders_seed,
            },
            "components": {
                "feeds": cfg.feeds and [{"name": f.name, "class": f.class_path, "params": f.params} for f in cfg.feeds],
                "venues": cfg.venues and [{"name": v.name, "class": v.class_path, "params": v.params} for v in cfg.venues],
                "actors": cfg.actors and [{"name": a.name, "class": a.class_path, "venue": a.venue, "channels": a.channels, "params": a.params, "strategy": (a.strategy if getattr(a, 'strategy', None) else None)} for a in cfg.actors],
            },
            "parent": base_info or None,
        }
        man_path = os.path.join("outputs", f"run_{ts}.json")
        with open(man_path, "w", encoding="utf-8") as mf:
            _json.dump(manifest, mf, indent=2)
        print(f"Manifest written to: {man_path}")
    except Exception as e:
        print(f"Warning: failed to write manifest: {e}")
if __name__ == "__main__":
    main()
