# Detection techniques

This document explains each detector's signal in depth — what real cheats
look like in production data, why the heuristic works, and the false-positive
considerations that have to be addressed before any of this lands in a live
ban pipeline.

## 1. Kinematic validation (`kinematic`)

**Catches:** speedhacks, teleport exploits, broken movement interpolators.

**How it works.** The server records a snapshot of every player's position on
each tick. The detector walks the snapshot stream and computes the horizontal
speed `||Δposition_xz|| / Δt`. Speeds above the player's class movement budget
(plus a small tolerance for floating-point error) are over-budget. A single
over-budget tick is dismissed as jitter; **`sustain_ticks`** consecutive
over-budget ticks are flagged.

**Real-world signature.** Speedhacks typically scale either the engine's
delta-time or the velocity vector by a constant. Both produce a stable
elevated baseline rather than a brief spike, which is exactly what the
detector keys on.

**False-positive considerations.** Network teleports caused by server
authority-corrections, knockback knockup, and ability dashes routinely
produce one or two over-budget ticks. Production systems make `sustain_ticks`
class-specific (a Tracer-style movement ability needs more headroom than a
default soldier).

## 2. Statistical aim analysis (`statistical_aim`)

**Catches:** aimbots, "magnet" aim assist abused by humans.

**How it works.** Two signals combine:

1. **Snap angular velocity** at fire ticks. We sum `|Δyaw| + |Δpitch|` for the
   tick the player presses fire. Anything above ~60° in a single 64 hz tick
   (≈3,840°/s) is well past human reflex bandwidth.
2. **Headshot rate** across all hits. A long-running headshot fraction above
   ~60% is far above the human baseline (18–35% in tactical FPS).

**Real-world signature.** Memory-reading aimbots compute a precise angle to
the target's head and write a single-frame mouse delta to align the camera.
The "snap" is the smoking gun. Smoothed aimbots try to mimic human-like aim
curves but still tend to overshoot the snap-velocity threshold on close-range
flicks.

**False-positive considerations.** "Hot drops" or surprise close-range fights
can briefly produce humanly impossible flicks. Production anti-cheats correlate
the snap with a target acquisition window and discount it if no enemy was
within the swept arc.

## 3. Visibility / line-of-sight (`visibility`)

**Catches:** wallhacks, ESP, "radar" cheats.

**How it works.** Two complementary signals:

1. **Wall-bang hits.** Shots that land while the target hitbox was occluded
   from the shooter's eye position. We use a slab-method ray test against the
   world's static AABBs.
2. **Tracking correlation.** Across the session, count how often the player's
   yaw delta points toward an enemy that is currently behind cover. A clean
   player has no information about hidden enemies, so this correlation should
   hover around chance (~50%). A wallhacker stays well above 60–70%.

**Real-world signature.** ESP overlays read enemy world positions and render
glyphs through walls. Players consistently pre-aim corners that they could
not have learned about from sound alone.

**False-positive considerations.** Audio cues, callouts, and prior sightings
all give honest players legitimate information about hidden enemies. The
correlation threshold has to account for the in-game audio model and the
engagement history.

## 4. Reaction-time analysis (`reaction_timing`)

**Catches:** triggerbots.

**How it works.** For each shot, find the earliest tick the player's view-ray
intersected an enemy hitbox. The reaction time is the elapsed time between
that acquisition tick and the fire tick. We compute the share of shots fired
faster than the human reaction floor (~150 ms — the detector's default is a
conservative 100 ms). Above 40% fast shots is highly suspicious.

**Real-world signature.** Triggerbots hook the input pipeline and inject a
click event the moment a pixel test or ray test hits an enemy. The reaction
distribution collapses onto a tight spike below ~30 ms.

**False-positive considerations.** Pre-firing a corner the player expected
the enemy to peek can produce extremely short measured reaction times because
the crosshair was already on the target before the snapshot. Production
systems combine reaction times with weapon-spread sampling to distinguish
pre-fires from triggerbots.

## 5. Behavioral / input pattern analysis (`behavioral`)

**Catches:** macros, scripted recoil control, autoclickers.

**How it works.** Inter-click intervals are gathered for each player. Two
signals derived from them:

- **Coefficient of variation (CV).** `pstdev(intervals) / mean(intervals)`.
  Human mouse activity sits in CV ≈ 0.2–0.6. A perfect macro produces CV ≈ 0.
- **Shannon entropy** of the discretized interval histogram. Humans produce
  multi-bit entropy easily; macros collapse the distribution onto a small
  number of values.

**Real-world signature.** Programmable mice and AutoHotkey macros replay
patterns with sub-millisecond precision. Even macros with intentional jitter
rarely reach human entropy levels.

**False-positive considerations.** Some weapons in some games have a fixed
fire cadence enforced by the engine itself (e.g. semi-auto rifles capped at
8 RPS). The detector must compute intervals only across player-driven actions,
not across server-clamped weapon cooldowns.

## 6. Client integrity (`integrity`)

**Catches:** memory tamper (CheatEngine, Detours hooks), DLL injection,
debuggers attached to the live process.

**How it works.** The simulation models a periodic integrity beacon: the
client sends its code-section checksum, its loaded module list, and a
"debugger present" flag. The detector compares each beacon against the
expected baseline:

- Mismatched checksum → checksum mismatch signal.
- Loaded module on the block-list → automatic high-confidence hit.
- Loaded module outside the allow-list → low-confidence "unknown module" signal
  for correlation with other detectors.
- Debugger flag set → high-confidence signal.

**Real-world signature.** Real anti-cheat agents do this and a lot more
(syscall hooks, kernel-mode integrity, hypervisor checks). The shape of the
data is the same.

**False-positive considerations.** Overlays (Discord, Steam), accessibility
tools, and OS updates can change the module list legitimately. Real systems
maintain a curated allow-list and only escalate when the unknown module
correlates with other behavioral signals.

## 7. Network anomalies (`network`)

**Catches:** packet replay, lag-switching, sequence-number forgery.

**How it works.** Two signals:

- **Sequence rewinds.** Honest UDP clients increment their sequence number
  monotonically. Repeated rewinds suggest replay attacks.
- **RTT outliers.** Rare but useful: a player with a normally-stable RTT that
  spikes for sustained periods may be using a lag switch.

**Real-world signature.** Replay-style network cheats inject duplicate or
reordered packets to confuse server-side hit registration; lag switches drop
the player's RTT to confuse the netcode's prediction window.

**False-positive considerations.** Genuine network issues produce both
patterns. Production systems require the network signal to coincide with
behavioral or kinematic signals before taking action.

## Aggregation: noisy-OR risk fusion

Each detector emits a `confidence ∈ [0, 1]`. The `DetectionEngine` aggregates
them into a single risk score using:

```
risk = 1 - Π (1 - confidence_i)
```

This is the classic noisy-OR independence assumption. It is well-behaved at
extremes (a single perfectly-confident detector saturates the risk score) and
naturally accumulates weak correlated signals into a strong combined verdict.
In production, the independence assumption is often violated and Bayesian
networks or learned classifiers are used instead — but noisy-OR is the right
starting point and is much easier to reason about during incident review.

## Further reading

- [VAC, EAC, BattlEye design notes](https://en.wikipedia.org/wiki/Anti-cheat_software)
- *Game Hacking* — Nick Cano, No Starch Press, 2016 (offensive perspective —
  read it to understand what defenders are up against).
- [Riot Vanguard write-up on driver-level wallhack defenses](https://technology.riotgames.com/news/demolishing-wallhacks-vanguards-direct3d-driven-perspective)
