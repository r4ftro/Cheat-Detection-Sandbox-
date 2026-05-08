# Ethical use

This project exists so defenders — game developers, security researchers,
students — can study the *shape* of cheating behavior in a safe, open setting.
It does not, and will not, contain working cheat code.

## Scope

Everything in this repository is a simulation:

- The "cheats" don't read real game memory, hook real input, or modify real
  network traffic. They mutate a synthetic event stream that exists only
  inside this Python process.
- The "detectors" run on that synthetic stream. None of them are production-
  hardened. The thresholds are illustrative, not benchmarked against real
  player data.
- The "world" is a flat arena with three boxes. It exists to make line-of-sight
  checks meaningful, not to model any real game.

## Permissible uses

- Teach a class on game security or anti-cheat design.
- Onboard new engineers to an anti-cheat team by walking through the code.
- Prototype a new detector idea before integrating it into a real anti-cheat
  pipeline.
- Stress-test an aggregation strategy (e.g. Bayesian fusion vs. noisy-OR) in
  a controlled environment.

## Out-of-scope uses

- **Do not** use this codebase as a starting point for a cheat. The cheat
  simulators are intentionally not connected to anything real — porting them
  to a real game requires both effort and intent, and is not what this
  repository is for.
- **Do not** deploy these detectors into a live ban pipeline without
  rigorous false-positive testing. Wrongful bans destroy player trust
  irreparably; the thresholds here are illustrative.
- **Do not** publish derivative work that removes the educational framing
  while keeping the cheat-simulator names. The framing is part of the
  disclosure model.

## Reporting issues

If you find a way the codebase could be misused that wasn't anticipated by
the framing above, please open an issue describing the concern. The project
will be updated to mitigate it.

## Attribution

Use of this codebase does not require attribution, but if you cite it in a
paper or talk, link the repository so others can study the source.
