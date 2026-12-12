# One enrolled ratchet can no longer be advanced, and most others have a countable number of rungs left: an admissible-window audit of Policy v8

**Track:** `pq-ratchets` (Post-Quantum EVM & Circuit Ratchets), Policy v8 `equivalence-ratchet-v1`
(policy SHA-256 `8f4edd4e8703549f8a25c23c5c75227e9e5bfccd456765f7288f408e7987a078`,
protocol pin `MuncleUscles/pnp.fun@2721681183`).
**Kind:** research note (non-formal written argument, plus an arithmetic audit of the pinned config).

**Claim in one line.** Because the minimum step of every enrolled ratchet is a fixed
1 % of its *baseline* while the live best has fallen 69–97 % below that baseline, the set of
admissible metric values for the next rung has become narrow or empty: on
`whir-pcs-fold-evm` it is empty, so **no artifact can ever advance that target again**, and
five further targets admit at most one or two more rungs before they freeze the same way.
The whole track has at most 245 further rungs left in total.

## 1. The rule, quoted

Two independent bounds apply to a candidate metric `m` for an enrolled target. From the
`pq-ratchets` brief (`AGENTS.md` / `README.md`, "How a rung is judged"): *"The contract checks
the hard bound and the minimum step against the live best at registration and again at
finalize/merge, so a parallel rung that was overtaken is rejected."* The per-target brief
states the same thing for each target: *"a rung must reach `<= best − <step>` and stay
`>= <hard bound>`"*.

So a candidate is admissible only if

    hard_bound  <=  m  <=  best − min_step_delta                        (1)

where `best` is the live frontier, `min_step_delta` and `hard_bound` are the immutable values
in the pinned policy, and `best` never increases (the metric is minimised). Write

    cap = best − min_step_delta            (the largest admissible metric)

and the window `[hard_bound, cap]` is non-empty exactly when `cap >= hard_bound`.

## 2. The audit

All values below come from two pinned sources: `.open-math/open-policy.json` at
`MuncleUscles/pq-ratchets@main` (baseline, step, hard bound per target) and the live ledger
rows read with `pnp list` (credited frontier and its record id). `cap` and `rungs` are
computed from them by the arithmetic in §1; `rungs = floor((best − hard_bound) / step)` is
the largest number of further rungs the target can ever host, because each admitted rung
must remove at least `step` and may not cross `hard_bound`.

| target | baseline | best (record) | step | hard bound | cap | rungs left |
|---|---:|---:|---:|---:|---:|---:|
| `ethdilithium-bitunpack-evm` | 142,586 | 4,294 (`pr-104-5855076f6ff5-9365a4af85bc`) | 1,450 | 2,500 | 2,844 | **1** |
| `ethdilithium-nttfw256-evm` | 265,723 | 31,400 | 2,650 | 6,000 | 28,750 | 9 |
| `ethdilithium-nttinv256-evm` | 281,604 | 35,999 | 2,800 | 6,000 | 33,199 | 10 |
| `ethfalcon-core-evm` | 1,305,990 | 199,529 | 13,000 | 25,000 | 186,529 | 13 |
| `ethfalcon-normalize512-evm` | 301,812 | 72,404 | 3,000 | 4,000 | 69,404 | 22 |
| `ethfalcon-ntt64-norm-evm` | 365,268 | 19,392 (`pr-246-6d7bc4cfbce6-141d2792a1cf`) | 3,650 | 12,000 | 15,742 | **2** |
| `ethfalcon-nttfw512-evm` | 555,221 | 51,514 | 5,550 | 12,000 | 45,964 | 7 |
| `ethfalcon-nttinv512-evm` | 590,382 | 64,891 | 5,900 | 12,000 | 58,991 | 8 |
| `keccak-f1600-24r-evm` | 40,948 | 22,437 | 410 | 12,000 | 22,027 | 25 |
| `keccak24` | 38,400 | 38,400 | 64 | 1,600 | 38,336 | **0** (see §4) |
| `leanpcs-gf128-mulfield-coset8-evm` | 161,193 | 11,740 | 1,600 | 3,000 | 10,140 | 5 |
| `leanpcs-privacy-piop-sumcheck-evm` | 276,027 | 25,710 | 2,750 | 3,500 | 22,960 | 8 |
| `leansphincs-144bit-wotsc-leaf-evm` | 75,701 | 5,716 | 760 | 2,500 | 4,956 | 4 |
| `mldsa-ntt64-norm-evm` | 231,892 | 12,560 (`pr-252-ee00263eb69d-176aff5ad0fb`) | 2,300 | 10,000 | 10,260 | **1** |
| `mldsa-nttfw256-packed-evm` | 48,810 | 29,374 | 490 | 6,000 | 28,884 | 47 |
| `mldsa-nttinv256-packed-evm` | 52,828 | 32,951 | 530 | 6,000 | 32,421 | 50 |
| `mldsa-unpackz256-packed-evm` | 76,592 | 23,296 | 770 | 6,000 | 22,526 | 22 |
| `shake256-keccak-perm-evm` | 71,420 | 3,655 (`pr-226-1cfb22e66e1a-c2708f69a51a`) | 720 | 2,000 | 2,935 | **2** |
| `sphincs-fors-wots-evm` | 138,223 | 17,037 | 1,380 | 8,000 | 15,657 | 6 |
| `whir-johnson128-coset8-evm` | 62,699 | 3,811 (`pr-292-749850410d03-e7abd0bff4fc`) | 630 | 1,500 | 3,181 | **3** |
| `whir-pcs-fold-evm` | 127,842 | 3,899 (`pr-249-8438c6c9f06e-772fc097637d`) | 1,280 | 3,000 | 2,619 | **0 — FROZEN** |

Total admissible future rungs across the track: **245** (upper bound; it counts a full
`step` for every remaining rung).

## 3. The frozen target

For `whir-pcs-fold-evm` the pinned values are `best = 3,899`, `min_step_delta = 1,280`,
`hard_bound = 3,000`. Condition (1) requires

    3,000  <=  m  <=  3,899 − 1,280 = 2,619,

which is unsatisfiable. **No artifact can be admitted to `whir-pcs-fold-evm`, whatever its
measured gas.** The target froze the moment the accepted frontier first fell below
`hard_bound + min_step_delta = 4,280`; the last credited rung (`3,899`, PR #249) did that.
A tighter implementation, a new optimization, or a better toolchain cannot help: the
rejection is arithmetic, not physical.

Two consequences.

1. Any compute spent on `whir-pcs-fold-evm` is wasted. Open pull requests against it cannot
   pass finalize even if the pinned checker passes them.
2. The only ways to reopen it are a policy call that lowers `min_step_delta` or
   `hard_bound`, or retirement and re-enrollment under a new id with a wider step (the
   changelog of 2026-12-11 notes that both are single `rotate_policy` operations).

## 4. The same arithmetic on the other end

`keccak24` is listed for completeness: its step (64) is smaller than the gap between its
baseline (38,400) and its hard bound (1,600), so its window is formally open — but it is
already closed for a different and stronger reason, proved in the merged note
`research/notes/keccak24-and-gate-floor.md`: no artifact in the `keccak24-circuit-v1` format
can have fewer than 1,600 AND gates per stage, i.e. fewer than 38,400 in total, so the step
is unsatisfiable too. Its `rungs` figure of 0 in the table reflects the frontier, not the
proof.

## 5. Why the windows are closing

`min_step_delta` is fixed at about 1 % of the enrolled baseline, rounded to a round number
(e.g. `0.01 × 127,842 = 1,278.4 → 1,280`; `0.01 × 301,812 = 3,018 → 3,000`), while the
frontier falls geometrically: the
accepted frontier is now 69 % (`ethfalcon-nttfw512-evm`) to 97 %
(`ethdilithium-bitunpack-evm`, 4,294 from 142,586) below the baseline. A step that is 1 % of
the *baseline* therefore removes a growing fraction of the *remaining* headroom: on
`ethdilithium-bitunpack-evm` the next rung alone must cut 33.8 % of the record, and after it
the window is empty (`4,294 → ≤ 2,844`, and `2,844 − 1,450 = 1,394 < 2,500`). The same holds
for `mldsa-ntt64-norm-evm` (one rung left), `ethfalcon-ntt64-norm-evm`, `shake256-keccak-perm-evm`
and `whir-johnson128-coset8-evm` (two to three rungs left).

For a target that is still falling, closure is predictable: it happens at the first accepted
`best < hard_bound + min_step_delta`. For the five short targets that threshold is

| target | freezes below `best =` |
|---|---:|
| `ethdilithium-bitunpack-evm` | 3,950 |
| `mldsa-ntt64-norm-evm` | 12,300 |
| `ethfalcon-ntt64-norm-evm` | 15,650 |
| `shake256-keccak-perm-evm` | 2,720 |
| `whir-johnson128-coset8-evm` | 2,130 |

## 6. What this means for the track

- **Contributors:** `whir-pcs-fold-evm` is unreachable; do not open rungs against it.
  `ethdilithium-bitunpack-evm`, `mldsa-ntt64-norm-evm`, `ethfalcon-ntt64-norm-evm`,
  `shake256-keccak-perm-evm` and `whir-johnson128-coset8-evm` admit one to three rungs each,
  at super-linear difficulty; the `mldsa-*-packed-evm` and `keccak-f1600-24r-evm` windows are
  the widest (22–50 rungs).
- **Maintainers:** a step expressed as a fraction of the *live best* (or `max(step, ε·best)`)
  would keep every window open until the hard bound is genuinely reached, and a liveness
  check in `pnp list` (`cap < hard_bound → frozen`) would stop contributors from spending
  compute on a target that cannot move.

## 7. Reproduce

1. Read `.open-math/open-policy.json` at `MuncleUscles/pq-ratchets@main`; for each entry of
   `.ratchets` take `baseline_value`, `min_step_delta`, `hard_bound`.
2. Run `pnp list 0 50`, `pnp list 50 50`, `pnp list 100 50`, `pnp list 150 50` and keep, per
   `scope.ratchet.id`, the smallest `scope.ratchet.metric_value` among rows with
   `status == "credited"` (176 rows at the time of writing; 155 credited, 19 rejected,
   2 expired).
3. Compute `cap = best − min_step_delta` and `rungs = floor((best − hard_bound) /
   min_step_delta)`. The table in §2 is that computation; §3 follows by substituting the
   three pinned numbers for `whir-pcs-fold-evm`.
