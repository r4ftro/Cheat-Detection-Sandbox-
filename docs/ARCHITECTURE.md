# Architecture

The sandbox is intentionally split into two pipelines that share a common
event vocabulary:

```
PlayerProfile + CheatProfile
            │
            ▼
   ┌──────────────────┐
   │ SimulationEngine │   ← deterministic tick loop (default 64 hz, 12 s)
   └────────┬─────────┘
            │ emits
            ▼
   GameEvent stream  ──►  snapshots, inputs, shots, packets, integrity reports
            │
            ▼
   ┌──────────────────┐
   │ DetectionEngine  │   ← fans events out to detectors
   └────────┬─────────┘
            │ aggregates
            ▼
        IncidentReport ──► text / JSON / HTTP / dashboard
```

## Modules

### `sandbox.core`

Pure data + simulation primitives.

- **`world.py`** — `Vector3`, `AABB`, `WorldRules`, `line_of_sight()`. The
  world is intentionally minimalist: a flat plane with a handful of axis-aligned
  bounding boxes that act as occluders. It's enough to demonstrate visibility
  detection without dragging in a physics engine.
- **`events.py`** — every event type the simulation produces. Plain dataclasses
  for cheap construction; Pydantic only at the API boundary.
- **`player.py`** — `PlayerProfile`, the configuration of a single simulated
  player (skill, spawn, optional list of cheats).
- **`engine.py`** — `SimulationEngine`. Deterministic tick loop that produces
  the event stream. Cheats are applied via well-defined hooks
  (`modify_input`, `modify_movement`, `leak_metadata`, `influence_packet`).

### `sandbox.cheats`

Educational cheat simulators. Each subclass of `CheatProfile` documents what
the real-world cheat does, then perturbs the engine's output streams in a
plausibly-cheaty way. **None of these classes contain working cheat code.**

### `sandbox.detectors`

Each detector implements `analyze(events, player_ids) -> list[DetectorResult]`.
Detectors only depend on the event stream and the world rules — never on a
cheat's internal state — which mirrors how real anti-cheat back-ends operate.

`DetectionEngine` runs all detectors and aggregates per-detector confidences
into a single risk score per player using a noisy-OR:
`risk = 1 - Π (1 - confidence_i)`.

### `sandbox.scenarios`

Bundles a `SimulationEngine` configuration (players + rules + seed + ticks)
into a named, reproducible scenario. Adding a new scenario is a one-function
change in `library.py`.

### `sandbox.reporting`

Renders an `IncidentReport` to:

- a colorized text report for the CLI,
- a JSON document for ingestion by other tools.

### `sandbox.server`

FastAPI app and static dashboard. The dashboard is plain HTML/JS/CSS so it
can be read top-to-bottom without a build step.

### `sandbox.cli`

`cds` entry point exposing `list`, `run`, `demo`, and `serve` subcommands.

## Determinism

Every simulation run is fully deterministic for a given `(scenario, seed)`
pair. The engine carries a per-player `random.Random` so cheats observe an
isolated RNG sequence — adding a new cheat does not change the determinism of
existing scenarios.

This determinism is essential for testing: detector unit tests assert on the
exact verdict produced by a specific scenario at a specific seed.

## Extensibility

Adding a new detector:

1. Subclass `Detector` in `src/sandbox/detectors/<name>.py`.
2. Implement `analyze(events, player_ids)`.
3. Export it from `sandbox.detectors.__init__` and add it to the default
   detection engine in `sandbox/scenarios/library.py`.
4. Add a unit test in `tests/`.

Adding a new cheat:

1. Subclass `CheatProfile` in `src/sandbox/cheats/<name>.py`.
2. Override the relevant hook(s).
3. Build a scenario in `library.py` that uses it.

Adding a new event type:

1. Extend `EventType` and add a dataclass in `events.py`.
2. Have the engine emit it where appropriate.
3. Update detectors / API serializers that care about it.
