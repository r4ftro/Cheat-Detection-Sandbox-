"""Tick-driven simulation engine.

The engine produces a stream of :class:`GameEvent` objects representing what
the *server* would observe: snapshots of player state, weapon shots, network
packet metadata, and periodic integrity reports. Cheats are applied per
player to perturb these streams in plausibly-cheaty ways.

The simulation is intentionally simple: a flat arena, two or more players,
brief encounters where one player is the "shooter" and others are targets
moving on patrol paths. The point is to give detectors something to chew on,
not to simulate a real shooter.
"""

from __future__ import annotations

import math
import random
import zlib
from dataclasses import dataclass, field

from sandbox.cheats.base import CheatContext
from sandbox.core.events import (
    EventType,
    GameEvent,
    InputSample,
    IntegrityReport,
    NetworkPacket,
    PlayerSnapshot,
    ShotEvent,
)
from sandbox.core.player import PlayerProfile
from sandbox.core.world import Vector3, WorldRules, line_of_sight


def _stable_hash(value: str) -> int:
    """Deterministic hash that doesn't depend on PYTHONHASHSEED."""
    return zlib.crc32(value.encode("utf-8"))


CLEAN_CODE_CHECKSUM = "1f04c1f0c1f04c1f04c1f04c1f04c1f0"
CLEAN_MODULES: tuple[str, ...] = (
    "kernel32.dll",
    "user32.dll",
    "vulkan-1.dll",
    "client_helper64.dll",
)


@dataclass
class _PlayerState:
    profile: PlayerProfile
    position: Vector3
    velocity: Vector3 = field(default_factory=lambda: Vector3(0.0, 0.0, 0.0))
    yaw: float = 0.0
    pitch: float = 0.0
    on_ground: bool = True
    seq: int = 0
    score_hits: int = 0
    score_shots: int = 0


@dataclass
class SimulationResult:
    """Output of one simulation run."""

    scenario: str
    seed: int
    rules: WorldRules
    players: list[PlayerProfile]
    events: list[GameEvent]

    @property
    def event_count(self) -> int:
        return len(self.events)

    def events_by_type(self, kind: EventType) -> list[GameEvent]:
        return [e for e in self.events if e.type is kind]


class SimulationEngine:
    """Drives a deterministic tick-based simulation."""

    def __init__(
        self,
        players: list[PlayerProfile],
        rules: WorldRules | None = None,
        seed: int = 1337,
        ticks: int = 64 * 12,  # 12 seconds @ 64 hz
        scenario: str = "custom",
    ) -> None:
        self.players = players
        self.rules = rules or WorldRules()
        self.seed = seed
        self.ticks = ticks
        self.scenario = scenario

    def _initial_state(self) -> dict[str, _PlayerState]:
        states: dict[str, _PlayerState] = {}
        for p in self.players:
            states[p.player_id] = _PlayerState(
                profile=p, position=p.spawn, yaw=p.yaw, pitch=p.pitch
            )
        return states

    def _patrol_velocity(self, state: _PlayerState, t: float, rng: random.Random) -> Vector3:
        # Targets walk a wide circle so the shooter has motion to track.
        if state.profile.player_id.startswith("target"):
            speed = self.rules.max_run_speed * 0.6
            theta = t * 0.6 + (_stable_hash(state.profile.player_id) % 1000 * 0.001 * 2 * math.pi)
            vx = speed * math.cos(theta)
            vz = speed * math.sin(theta)
            return Vector3(vx, 0.0, vz)
        # The shooter strafes back and forth at just under the run cap so a
        # speed multiplier pushes them visibly past the kinematic budget.
        peak = self.rules.max_run_speed * 0.95
        phase = t * 1.2 + (_stable_hash(state.profile.player_id) % 1000) * 0.001 * 2 * math.pi
        vx = peak * math.sin(phase)
        vz = peak * 0.35 * math.cos(phase * 1.7)
        return Vector3(vx, 0.0, vz)

    def _baseline_input(
        self,
        state: _PlayerState,
        snapshot: PlayerSnapshot,
        targets: list[PlayerSnapshot],
        rng: random.Random,
    ) -> InputSample:
        sample = InputSample(
            tick=snapshot.tick,
            t=snapshot.t,
            player_id=state.profile.player_id,
            mouse_dx=0.0,
            mouse_dy=0.0,
        )
        if state.profile.player_id.startswith("target"):
            return sample
        # Shooters rough-track the nearest target with significant tracking lag
        # plus jitter. This is what a legitimate human player looks like: the
        # camera orbits the target rather than locking on, so by the time the
        # player pulls the trigger the view-on-target streak is already several
        # ticks long. Cheats stand out against this baseline:
        #   * triggerbots fire on the very first tick the streak begins (instant
        #     reactions), collapsing the reaction-time distribution onto ~0 ms.
        #   * aimbots inject huge mouse deltas on the fire tick (snap), well
        #     above the kinematic budget the human pan ever produces.
        #   * macros override the trigger schedule with a periodic pulse, which
        #     stands out against the noisy random fire interval.
        # Shooters pan their view at a steady, deterministic rate. The pan
        # sweeps the camera across the arena -- targets cross the crosshair
        # briefly each time the view passes them. This pattern is what makes
        # cheats stand out against the baseline:
        #   * triggerbots fire on the leading edge of every crossing (streak=1
        #     in the reaction-time analysis), collapsing the reaction-time
        #     distribution onto ~0 ms.
        #   * aimbots inject huge mouse deltas on the fire tick that dwarf
        #     the steady pan rate.
        #   * macros override the trigger schedule with a periodic pulse,
        #     producing inter-click intervals with near-zero variance.
        # Pan rate ~1.0 rad/s = ~0.9 deg/tick at 64 hz; the triggerbot's
        # 1.5 deg tolerance lasts ~3 ticks per pass. Pitch is held near
        # the horizon (with tiny jitter and a restoring force) so the view
        # actually grazes targets at y = 0 instead of drifting up or down.
        pan_rate = 1.0  # rad / sec
        pan_dir = 1.0 if (_stable_hash(state.profile.player_id) & 1) else -1.0
        sample.mouse_dx = pan_dir * pan_rate * self.rules.tick_dt + (rng.random() - 0.5) * 0.01
        sample.mouse_dy = (rng.random() - 0.5) * 0.004 - state.pitch * 0.05
        # Random trigger pulls. Skilled players trigger a bit more often.
        if rng.random() < 0.05 + 0.03 * state.profile.skill:
            sample.fire = True
        return sample

    def run(self) -> SimulationResult:
        rng = random.Random(self.seed)
        states = self._initial_state()
        events: list[GameEvent] = []
        cheat_rngs: dict[str, random.Random] = {
            pid: random.Random(self.seed ^ (_stable_hash(pid) & 0xFFFFFFFF)) for pid in states
        }

        for tick in range(self.ticks):
            t = tick * self.rules.tick_dt

            # 1) Build snapshots for the start of this tick.
            snapshots: dict[str, PlayerSnapshot] = {}
            for pid, st in states.items():
                snapshots[pid] = PlayerSnapshot(
                    tick=tick,
                    t=t,
                    player_id=pid,
                    position=st.position,
                    velocity=st.velocity,
                    yaw=st.yaw,
                    pitch=st.pitch,
                    on_ground=st.on_ground,
                )
                events.append(GameEvent(EventType.SNAPSHOT, tick, t, pid, snapshots[pid]))

            # 2) Compute inputs (with cheat overrides).
            for pid, st in states.items():
                others = [s for opid, s in snapshots.items() if opid != pid]
                targets = [s for s in others if s.player_id.startswith("target")]
                sample = self._baseline_input(st, snapshots[pid], targets, rng)
                ctx = CheatContext(
                    tick=tick,
                    t=t,
                    rules=self.rules,
                    rng=cheat_rngs[pid],
                    self_snapshot=snapshots[pid],
                    others=others,
                )
                for cheat in st.profile.cheats:
                    sample = cheat.modify_input(ctx, sample)

                events.append(GameEvent(EventType.INPUT, tick, t, pid, sample))

                # Apply yaw/pitch from input.
                st.yaw = (st.yaw + sample.mouse_dx + math.pi) % (2 * math.pi) - math.pi
                st.pitch = max(-math.pi / 2, min(math.pi / 2, st.pitch + sample.mouse_dy))

                # Build movement velocity from baseline patrol + cheat override.
                v = self._patrol_velocity(st, t, rng)
                for cheat in st.profile.cheats:
                    v = cheat.modify_movement(ctx, v)
                st.velocity = v
                st.position = Vector3(
                    st.position.x + v.x * self.rules.tick_dt,
                    st.position.y,
                    st.position.z + v.z * self.rules.tick_dt,
                )

                # Resolve fire.
                if sample.fire:
                    self._resolve_shot(events, tick, t, st, snapshots, rng)

                # Network packet (cheat may rewind).
                seq = st.seq
                for cheat in st.profile.cheats:
                    seq = cheat.influence_packet(ctx, seq)
                packet = NetworkPacket(
                    tick=tick,
                    t=t,
                    player_id=pid,
                    seq=seq,
                    kind="state",
                    rtt_ms=18.0 + rng.random() * 6.0,
                    payload_size=240,
                )
                events.append(GameEvent(EventType.PACKET, tick, t, pid, packet))
                st.seq = max(st.seq + 1, seq + 1)

                # Integrity beacon every second.
                if tick % int(self.rules.tick_rate_hz) == 0:
                    leaks = {}
                    for cheat in st.profile.cheats:
                        leaks.update(cheat.leak_metadata(ctx))
                    report = IntegrityReport(
                        tick=tick,
                        t=t,
                        player_id=pid,
                        code_checksum=str(leaks.get("fake_checksum", CLEAN_CODE_CHECKSUM)),
                        loaded_modules=tuple(leaks.get("extra_modules", CLEAN_MODULES)),
                        debugger_present=bool(leaks.get("debugger", False)),
                    )
                    events.append(GameEvent(EventType.INTEGRITY, tick, t, pid, report))

        return SimulationResult(
            scenario=self.scenario,
            seed=self.seed,
            rules=self.rules,
            players=self.players,
            events=events,
        )

    def _resolve_shot(
        self,
        events: list[GameEvent],
        tick: int,
        t: float,
        shooter: _PlayerState,
        snapshots: dict[str, PlayerSnapshot],
        rng: random.Random,
    ) -> None:
        shooter_pos = shooter.position
        shooter_eye = Vector3(shooter_pos.x, shooter_pos.y + 1.6, shooter_pos.z)
        view = Vector3(
            math.cos(shooter.pitch) * math.sin(shooter.yaw),
            -math.sin(shooter.pitch),
            math.cos(shooter.pitch) * math.cos(shooter.yaw),
        )
        best_target_id: str | None = None
        best_dot = -1.0
        best_visible = False
        for pid, snap in snapshots.items():
            if pid == shooter.profile.player_id:
                continue
            to = snap.position - shooter_pos
            d = to.length()
            if d < 1e-3:
                continue
            dot = view.dot(Vector3(to.x / d, to.y / d, to.z / d))
            if dot > best_dot:
                best_dot = dot
                best_target_id = pid
                best_visible = line_of_sight(shooter_eye, snap.position, self.rules.occluders)

        # Miss probability scales with skill and angular offset.
        skill = shooter.profile.skill
        ang_err = math.acos(max(-1.0, min(1.0, best_dot)))
        clean_hit_prob = max(0.0, 1.0 - ang_err * 6.0) * (0.5 + 0.5 * skill)
        if any(c.name == "aimbot" for c in shooter.profile.cheats):
            clean_hit_prob = 0.95
        hit = bool(best_target_id) and best_visible and rng.random() < clean_hit_prob
        headshot = hit and rng.random() < (
            0.85 if any(c.name == "aimbot" for c in shooter.profile.cheats) else 0.18 + 0.2 * skill
        )

        shot = ShotEvent(
            tick=tick,
            t=t,
            player_id=shooter.profile.player_id,
            target_id=best_target_id,
            hit=hit,
            headshot=headshot,
            aim_origin=shooter_eye,
            aim_direction=view,
            target_visible=best_visible,
        )
        shooter.score_shots += 1
        if hit:
            shooter.score_hits += 1
        events.append(GameEvent(EventType.SHOT, tick, t, shooter.profile.player_id, shot))
