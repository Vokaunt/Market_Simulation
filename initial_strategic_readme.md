# MarketSim — Project Structure & README (Starter Blueprint)

> Goal: a modular market simulation platform to study how heterogeneous actors (retail, corporates, market‑makers, whales/funds) behave under varying market information, venue rules, and UI‑driven interventions.
>
> Design principles: **pluggable**, **config‑driven**, **event‑sourced**, **deterministic by seed**, **UI‑controllable** during runs.

---

## 1) Repository layout (no code yet)

```
marketsim/
  __init__.py
  core/
    clock.py            # Discrete-time / event-driven clock; sim<->wall time mapping
    engine.py           # Simulation loop, dependency injection, lifecycle hooks
    events.py           # Event types (orders, fills, news, macro ticks, UI actions)
    registry.py         # Plugin discovery & object factory (actors, venues, feeds)
    config.py           # Load/validate configs; schema definitions
    state.py            # Canonical sim state (positions, cash, inventories, PnL)
  interfaces/
    protocols.py        # Typed ABCs/Protocols for Actors, Venues, Feeds, UI bridge
  actors/
    base.py             # Shared utilities/mixins for actors (alpha, risk, routing)
    retail_investor.py  # Example placeholder (no code)
    corporate.py        # Example placeholder (no code)
    market_maker.py     # Example placeholder (no code)
    whale_fund.py       # Example placeholder (no code)
    strategies/         # Strategy components actors can compose
  venues/
    base.py             # Venue interface (open hours, latency, order handling)
    order_book.py       # Generic limit order book abstraction
    settlement.py       # Cash/asset movements; withdrawal & deposit delays
    exchange_x.py       # Example placeholder venue (no code)
  data/
    feeds/
      base.py           # Market information feed interface (macro/news/idiosyncratic)
      synthetic_economy.py # Stochastic macro factors; regimes
      news_events.py    # Discrete exogenous events; asymmetric dissemination
    loaders/            # CSV/Parquet readers if needed later
    stores/             # Snapshots & event-store backends
  ui/
    api/
      server.py         # FastAPI (or similar) to control a running sim via HTTP/WebSocket
      schemas.py        # Pydantic schemas for UI<->engine messages
    dashboard/
      app.py            # Plotly Dash/Streamlit/Gradio front-end (interactive graphs)
  serialization/
    snapshot.py         # Save/restore sim state; deterministic replays
  utils/
    logging.py          # Structured logging; run IDs; timing
    random.py           # RNG seed mgmt; reproducibility
    math.py             # Common math/probability helpers

scripts/
  run_simulation.py     # CLI entrypoint to start a sim from a config
  replay.py             # Replay a saved run deterministically

configs/
  default.toml          # Root config composed of scenario + actors + venues + ui
  scenarios/
    baseline.yaml       # Example scenario (parameters, horizon, seeds)
  actors/
    retail.toml         # Example actor parameter bundles
    market_maker.toml
    whale_fund.toml
  venues/
    exchange_x.toml     # Venue hours, fees, latency, deposit/withdraw rules
  ui/
    dashboard.toml      # Ports, charts enabled, update intervals

tests/
  unit/                 # Per-module tests
  integration/          # Multi-module tests (e.g., actor-venue interactions)
  scenarios/            # Golden/regression tests for scenarios (outputs hashed)

docs/
  architecture.md       # Deep-dive diagrams & rationale
  notebooks/            # Optional exploration notebooks (no runtime dependency)

.github/
  workflows/ci.yml      # Lint + tests + type-checks (mypy/ruff/pytest)

pyproject.toml          # Build & deps (or setup.cfg + requirements)
README.md               # (generated from this document as a starter)
LICENSE
```

---

## 2) High-level architecture

**Event-driven core**
- Everything is an event: market ticks, order submissions, fills, macro-news, UI injections.
- Central **Engine** consumes a priority queue of events keyed by **simulated time**, emitted by **Actors**, **Venues**, and **Feeds**.
- **Clock** manages discrete steps vs. continuous timestamps and supports wall-time throttling for UI.

**Pluggability**
- **Registry** loads components via import paths declared in config (simple) or via Python entry points later (advanced).
- New actor/venue/feed → just add a module and register its class path in config; no core edits.

**Information asymmetry**
- **Feeds** publish to **channels** with per-actor **latency, noise, or access permissions**.
- Actors subscribe to specific channels; the Engine enforces delivery delays.

**Venues & working hours**
- Venues expose `is_open(sim_time)`; define calendars/timezones; enforce submission/settlement delays and cash/asset transfer rules.

**State & persistence**
- Canonical **State** tracks positions, cash, inventory, pending orders, PnL.
- **Snapshot**/replay for deterministic research & regression tests.

**UI contract**
- A slim **API server** (FastAPI/WebSocket) mediates: start/pause/step, inject event (e.g., shock), list actors, pull timeseries.
- A separate **Dashboard** renders interactive graphs (positions, order book depth, PnL) and sends user actions to the API.

---

## 3) Data flow at a glance

1. Config file specifies scenario (horizon, seeds), actor roster, venues, feeds, and UI options.
2. `scripts/run_simulation.py` builds an Engine using `core.config` + `core.registry`.
3. Engine seeds RNG, boots **Feeds** (macro/news), **Venues** (LOBs + calendars), **Actors**.
4. Engine advances **Clock**; consumes next event from queue; dispatches it to subscribers.
5. **Actors** process information, update internal state/strategies, and submit orders or queries to **Venues**.
6. **Venues** match orders, emit trades/fills/rejections, update balances with delays; publish market data.
7. **UI** polls/pushes: renders charts; user triggers (pause, step, inject shock) are turned into events and enqueued.
8. **Serialization** can snapshot/restore state for long runs or replays.

---

## 4) Configuration (config-first)

- **`configs/default.toml`** composes sub-configs via includes.
- Keys (suggested):
  - `simulation`: horizon, start_time, seed, time_model (fixed step vs. event-driven)
  - `feeds`: list with class path, params, channels, latencies
  - `venues`: list with class path, trading_calendar, fees, latency, deposit/withdraw rules
  - `actors`: list with class path, initial capital, strategy config, channel permissions
  - `ui`: enable, server host/port, metrics to stream, update_interval_ms
  - `logging`: level, run_id format, sinks (console/file/json)

*Example (illustrative):*
```toml
[simulation]
start_time = "2025-01-01T09:00:00"
hours = 48
seed = 42
mode = "event"  # or "fixed_step"

[[feeds]]
class = "marketsim.data.feeds.synthetic_economy.SyntheticEconomy"
channel = "macro"
params = { regime_switch_prob = 0.02, vol = 0.3 }

[[feeds]]
class = "marketsim.data.feeds.news_events.NewsEvents"
channel = "news"
params = { shock_lambda = 0.1, impact = "idiosyncratic" }

[[venues]]
class = "marketsim.venues.exchange_x.ExchangeX"
calendar = "US/Eastern"
open = "09:30"
close = "16:00"
fees_bps = 0.5
latency_ms = 20
deposit_delay_s = 3600
withdraw_delay_s = 7200

[[actors]]
class = "marketsim.actors.retail_investor.RetailInvestor"
name  = "retail_01"
capital = 10000
channels = ["macro"]
strategy = { kind = "threshold", buy_z = 1.0, sell_z = -1.0 }

[[actors]]
class = "marketsim.actors.market_maker.MarketMaker"
name  = "mm_01"
capital = 500000
channels = ["macro", "news"]
strategy = { spread_bps = 5, inventory_target = 0 }

[ui]
enabled = true
server = { host = "127.0.0.1", port = 8000 }
metrics = ["price", "depth", "positions", "pnl"]
```

---

## 5) Extensibility contracts (no code, just interfaces to target)

**Actors** (consume feeds, act on venues)
- Required: `on_event(event, now)`, `step(now)`, `submit(order)`, `observe(channel, payload)`
- Optional hooks: `on_startup()`, `on_shutdown()`, `metrics()`

**Venues** (order handling & calendars)
- Required: `is_open(now)`, `submit(order)`, `cancel(id)`, `query_depth()`, `settle(now)`
- Emit: `Trade`, `Reject`, `BookUpdate`, `CashMovement`

**Feeds** (publish exogenous info)
- Required: `bootstrap(now)`, `next_event_after(now)`, `deliver(subscribers)`
- Support per-subscriber `latency`, `noise`, `access` controls.

**UI Bridge**
- WebSocket topics: `metrics/price`, `metrics/pnl`, `events/inject`, `control/{pause|resume|step}`
- Engine ensures UI actions are enqueued as events with timestamps.

---

## 6) Testing & reproducibility

- **Unit tests** for pure logic; **integration tests** for actor↔venue behavior; **scenario tests** run a short sim and assert on summary stats.
- Fix RNG seeds and hash key outputs (e.g., PnL time series) for regression alerts.
- CI: ruff (lint), mypy (types), pytest (tests), coverage gates.

---

## 7) Development workflow

1. Create a virtualenv and add core dev deps in `pyproject.toml`.
2. Draft minimal implementations for `core/clock.py`, `core/events.py`, `core/engine.py`.
3. Implement a trivial **SyntheticEconomy** feed and a **passive venue** that echoes prices.
4. Add one simple **retail actor** to validate event loop.
5. Stand up `ui/api/server.py` with one endpoint: `POST /control/step` and `GET /metrics/price`.
6. Wire `scripts/run_simulation.py` to launch Engine + UI.
7. Add tests for the above and lock seeds.

---

## 8) README.md (starter text)

```markdown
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
1. **Install** (after you add code):
   ```bash
   uv venv && uv pip install -e .  # or: python -m venv .venv && pip install -e .
   ```
2. **Configure**: Edit `configs/default.toml` and scenario files in `configs/scenarios/`.
3. **Run**:
   ```bash
   python scripts/run_simulation.py --config configs/default.toml
   ```
4. **UI**: Open the dashboard (port from `configs/ui/dashboard.toml`) to watch metrics and inject events.

## Core Concepts
- **Engine** orchestrates an event queue keyed by simulated time.
- **Clock** defines the time model (event-driven vs. fixed-step).
- **Feeds** publish macro/news data to channels with optional per-actor latency.
- **Venues** implement order intake, matching, calendars, and settlement.
- **Actors** subscribe to channels and place/cancel orders based on strategies.

## Adding Components
- **New Actor**: create a file in `marketsim/actors/` and register its class path in the config.
- **New Venue**: implement the `Venue` protocol in `marketsim/venues/` and add a venue config.
- **New Feed**: implement the `Feed` protocol in `marketsim/data/feeds/` and add to `feeds` list in the config.

## Configuration
Use `configs/default.toml` to compose scenario, actors, venues, and UI. See `configs/scenarios/baseline.yaml` for scenario-level parameters (horizon, seeds, regime settings).

## Testing
```bash
pytest -q
```

## Roadmap (suggested)
- [ ] Minimal engine + one feed + one venue + one actor
- [ ] Plotly Dash dashboard: price, depth, positions, PnL
- [ ] Order book & basic market-making
- [ ] Multi-venue routing and transfer delays
- [ ] Asymmetric news channel with actor-specific latencies
- [ ] Snapshot/replay + golden tests for scenarios
- [ ] Strategy library (threshold, mean-reversion, MOM, MM inventory control)

## License
Choose a license (MIT/BSD-3/Apache-2.0) based on your preference.
```

---

## 9) Naming & packaging

- Top-level package name: `marketsim` (PEP 8 compliant), importable for experiments.
- Optional extras: `marketsim[ui]` for UI deps; `marketsim[dev]` for lint/type/test tools.

---

## 10) Next steps (you can start here)

- Copy this structure into your IDE.
- Create empty modules as shown; paste the README text into `README.md`.
- Begin with the minimal Engine (event queue + clock) and stubbed Actor/Venue/Feed to validate the loop.
- Decide on UI stack (Plotly Dash is a good first pick) and wire minimal metrics.

---

*This blueprint avoids implementation code and focuses on a clean, extensible structure so you can add/remove parts without touching the core.*

