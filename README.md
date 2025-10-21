# MarketSim

MarketSim is a modular, event-driven market simulation framework for research on heterogeneous agent behavior under varying market information and venue rules. It supports interactive UI controls and live visualization.

## Features (initial scope)
- Discrete-event simulation engine with deterministic seeds
- Pluggable Actors (retail, corporate, market-maker, funds/whales)
- Pluggable Venues with calendars, fees, latency, settlement rules
- Information asymmetry via feeds, channels, and per-actor latencies
- Interactive UI (dashboard) to visualize and inject events during runs
- Snapshot/replay for reproducible experiments

## Repo Structure
See `/marketsim` and `/configs` directories for core, plugins, and scenario configs.

## Getting Started
1. Install (once packaging is added):
   ```bash
   pip install -e .
   ```
2. Configure: Edit `configs/default.toml` and scenario files in `configs/scenarios/`.
3. Run:
   ```bash
   python scripts/run_simulation.py --config configs/default.toml
   ```
4. UI: Planned in roadmap (FastAPI + dashboard). Not required for this prototype.

## Core Concepts
- Engine orchestrates an event queue keyed by simulated time.
- Clock defines the time model (event-driven vs. fixed-step).
- Feeds publish macro/news data to channels with optional per-actor latency.
- Venues implement order intake, matching, calendars, and settlement.
- Actors subscribe to channels and place/cancel orders based on strategies.

## Adding Components
- New Actor: create a file in `marketsim/actors/` and register its class path in the config.
- New Venue: implement the `Venue` protocol in `marketsim/venues/` and add a venue config.
- New Feed: implement the `Feed` protocol in `marketsim/data/feeds/` and add to `feeds` list in the config.

## Configuration
Use `configs/default.toml` to compose scenario, actors, venues, and UI. A minimal baseline is already provided.

## Testing
You can add tests later (pytest + mypy + ruff). For now, do a smoke run with the script above.

## Roadmap (suggested)
- [ ] Minimal engine + one feed + one venue + one actor (this prototype)
- [ ] Plotly Dash dashboard: price, positions, PnL
- [ ] Order book & basic market-making
- [ ] Multi-venue routing and transfer delays
- [ ] Asymmetric news channel with actor-specific latencies
- [ ] Snapshot/replay + golden tests for scenarios
- [ ] Strategy library (threshold, mean-reversion, momentum, MM inventory control)

## Web UI: Replay and Run (prototype)
A minimal web interface to replay simulation CSVs and launch new runs is included (no external dependencies).

How to use:
1. (Optional) Run a simulation to produce a CSV in outputs/:
   python scripts\run_simulation.py --config configs\default.toml --realtime --speed 1.0
2. Start the web server (serves web/ and outputs/):
```bash
   python scripts\web_replay_server.py 8000
```
3. Open your browser at http://127.0.0.1:8000
   - Pick a CSV file from the dropdown (populated from outputs/) to replay
   - Controls: Play, Pause, Step ◀/▶, Jump to index, Speed slider, optional actor filter
   - Keyboard: Space (play/pause), Arrow Left/Right (step)
   - Parameters panel: Load defaults, edit JSON config, set realtime/speed, or branch from current run/step, then click Run. The server will execute scripts/run_simulation.py and new outputs will appear and be selectable.

Notes:
- The web player parses Recorder CSV format (columns: time, price, name:cash, name:pos, name:equity, channel:value like macro:z).
- Playback is client-side and not tied to real engine runtime; adjust speed as needed.

## Branching re-run (resume from step)
You can start a new run from any frame of an existing CSV and run for a fixed number of frames. The new run writes a CSV and a JSON manifest that includes starting conditions and parent linkage so the web UI can show run dependencies.

Examples:
- Start from step 120 of a base CSV and run 60 frames at 2x realtime, with a label:
  python scripts\run_simulation.py --config configs\default.toml --from-csv outputs\run_YYYYmmdd_HHMMSS.csv --start-step 120 --steps 60 --realtime --speed 2.0 --label "tweak A"

Outputs:
- outputs/run_*.csv — time-series (now also includes channel values like macro:z)
- outputs/run_*.json — manifest with:
  - csv path, created time, optional label
  - simulation section (start/end/step/seed and holders params)
  - components (feeds/venues/actors and params)
  - parent { base_csv, start_step } if this run is branched from another

Web UI: the right-side “Runs & Branches” panel shows a tree with roots (base runs) and their children. Child nodes are annotated with “(from step X)”. Click “Load” on any node to load its CSV into the player.

## License
Choose a license (MIT/BSD-3/Apache-2.0) based on your preference.
