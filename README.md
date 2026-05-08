# Cheat Detection Sandbox

> An educational simulation of how modern anti-cheat systems detect cheating in
> multiplayer games. **No working cheat code, no real game integration.** It's
> a teaching tool for game developers, security researchers, and students.

The sandbox generates a deterministic stream of synthetic gameplay events
(player snapshots, inputs, weapon shots, network packets, integrity beacons)
and runs a pipeline of detectors against them. Each detector explains *why*
the patterns it found are suspicious, so the project doubles as a curriculum
on the techniques real anti-cheat systems use.

```
                  +-----------------+      +-----------------+
   Scenarios ---> | SimulationEngine | ---> | DetectionEngine | ---> Incident
                  +-----------------+      +-----------------+      Report
                            |                       |
                            |                       +-- Kinematic
                            |                       +-- Statistical aim
                            +-- Cheats applied      +-- Visibility (wallhack)
                                per player          +-- Reaction timing
                                                    +-- Behavioral (macros)
                                                    +-- Integrity (checksums)
                                                    +-- Network (replay/RTT)
```

## Features

- **Pluggable detectors** for the seven classes of cheats most commonly seen in
  online shooters.
- **Cheat simulators** that perturb the event stream in plausibly-cheaty ways
  (no actual cheat code is shipped).
- **Deterministic scenarios** — every run with the same seed produces the same
  events, so detectors can be unit tested.
- **CLI runner** (`cds`) and a **FastAPI dashboard** for visual exploration.
- **Educational content baked into every signal** — each detector emits an
  explanation of the pattern so the reader learns the technique, not just the
  verdict.

## Installation

The sandbox supports Python 3.10 or newer.

```bash
git clone https://github.com/r4ftro/Cheat-Detection-Sandbox-.git
cd Cheat-Detection-Sandbox-
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## Quick start

```bash
# List built-in scenarios and detectors
cds list

# Run the all-in-one demo (one clean player + several distinct cheats)
cds demo

# Run a single scenario
cds run aimbot
cds run speedhack --seed 42
cds run macro --json --output macro.report.json

# Launch the dashboard at http://127.0.0.1:8000
cds serve
```

### CLI sample output

```
$ cds run speedhack --no-color
Scenario:  speedhack  (seed=1337)
Detectors: kinematic, statistical_aim, visibility, reaction_timing, behavioral, integrity, network

  Player: Speedhack User (hero) — CHEATING [risk=0.91]
    Declared cheats: speedhack
    [kinematic] CHEATING confidence=0.85
      - Sustained over-budget movement: 14.32 m/s
          Player exceeded the 12.60 m/s ceiling for 3 ticks in a row...
          evidence={'observed_m_s': 14.318, 'limit_m_s': 12.6, 'sustain_ticks': 3}

  Player: Bot A (Patrol) (target_a) — CLEAN [risk=0.00]
    ...
```

### Dashboard

`cds serve` starts a FastAPI app at `http://127.0.0.1:8000` with a single-page
dashboard. Pick a scenario, hit **Run**, and inspect:

- per-player verdict and aggregated risk score (noisy-OR fusion of detector
  confidences),
- every signal that fired with its evidence and a plain-English explanation,
- a filterable timeline of the synthetic events that drove the report.

## Built-in scenarios

| Name              | What it simulates                                                  |
| ----------------- | ------------------------------------------------------------------ |
| `clean_baseline`  | Skilled but legitimate player. Should produce no signals.          |
| `aimbot`          | View snaps onto the closest enemy on every fire.                   |
| `speedhack`       | Movement velocity scaled above the world rules.                    |
| `wallhack`        | Pre-aim through occluders.                                         |
| `triggerbot`      | Auto-fire the moment the crosshair touches an enemy.               |
| `macro`           | Perfectly periodic clicking via a programmable macro.              |
| `memory_tamper`   | Integrity beacon shows a tampered checksum and unknown DLLs.       |
| `packet_replay`   | Client occasionally rewinds packet sequence numbers.               |
| `all_in_one`      | Mixed lobby with one clean player and several distinct cheats.     |

## Detectors at a glance

| Detector            | Catches                | Key signal                                                   |
| ------------------- | ---------------------- | ------------------------------------------------------------ |
| `kinematic`         | speedhacks, teleports  | sustained position deltas exceeding the rules' speed cap     |
| `statistical_aim`   | aimbots                | super-human angular flick on fire ticks; headshot rate spike |
| `visibility`        | wallhacks              | hits while target is occluded; aim correlated with hidden enemies |
| `reaction_timing`   | triggerbots            | shots within milliseconds of target acquisition              |
| `behavioral`        | macros, scripts        | near-zero coefficient of variation of click intervals        |
| `integrity`         | memory tamper / DLL    | checksum mismatch, block-listed module, debugger flag        |
| `network`           | packet replay, lag-switch | non-monotonic sequence numbers, RTT outliers              |

For a deeper dive, read [`docs/DETECTION_TECHNIQUES.md`](docs/DETECTION_TECHNIQUES.md).

## Project layout

```
src/sandbox/
├── core/        # Vector3, world rules, event types, simulation engine
├── cheats/      # Educational cheat simulators (no real cheat code)
├── detectors/   # Detection modules + aggregation engine
├── reporting/   # Text + JSON renderers for incident reports
├── scenarios/   # Pre-built scenarios, default detector composition
├── server/      # FastAPI dashboard + static front-end
└── cli.py       # `cds` entry point
tests/           # pytest suite
docs/            # ARCHITECTURE, DETECTION_TECHNIQUES, ETHICS
```

## Running tests and lint

```bash
pip install -e ".[dev]"
ruff check .
pytest
```

## Why simulate?

Real anti-cheat systems are expensive to study: their source code is closely
guarded, their detection thresholds are intentionally opaque, and reproducing
edge cases requires real cheat tooling, which is both illegal and unsafe to
distribute. By producing synthetic event streams that mimic the *shape* of
cheating behavior, this project lets engineers learn the techniques in the
open without ever needing to handle a real cheat.

## Ethical use

Read [`docs/ETHICS.md`](docs/ETHICS.md). In short: this project is for defense.
Don't use it as a starting point for a cheat. Don't deploy detectors built on
top of it without rigorous false-positive testing — production anti-cheat is
adversarial and the cost of a wrongful ban is high.

## License

MIT — see [`LICENSE`](LICENSE).
