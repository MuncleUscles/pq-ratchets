# Decidable-arithmetic floor on `ethfalcon-normalize512-evm`

Kind: `failed-approach` note. Nothing here is a theorem. The note records a measured
boundary of the pinned `evm-equivalence-v1` checker on one enrolled target, so that other
contributors can judge whether more effort on that target can pay.

## 1. What was measured

| quantity | value | source |
|---|---:|---|
| live frontier (PR #219) | 72,404 exec_gas | reproduced with `anvil` 1.10.0 on the pinned artifact |
| `min_step_delta` | 3,000 | `.open-math/open-policy.json` |
| qualifying ceiling | 69,404 | 72,404 − 3,000 |
| `hard_bound` | 4,000 | target config |
| `max_codesize` | 989 B | target config |
| reference (ZKNox ETHFALCON@5d60fa17) | 301,812 | `baselines/.../Target.sol` |

The naive per-lane structure is fixed by the reference semantics: 1,024 lanes (512 for the
`s1` difference and 512 for `s2`), each reduced modulo `q = 12289`, centered to
`min(d, q − d)`, squared and accumulated, plus three compact-range passes.

## 2. A 59,784-gas candidate that the checker cannot decide

A kernel was generated (Python emitter → bytecode, 989 B, MIT SPDX, Yul `verbatim` source
that the pinned solc rebuilds byte-identically). It fuses the `s1` and `s2` passes into one
16-lane block, pre-biases each packed word so no array is expanded, and centers each lane
with `(x mod q) − 6144`; squaring removes the sign, so no select is needed. Measured
59,784 gas — 12,620 below the frontier and 17.4% under it.

It is correct: a 64-case differential fuzz against a Python model of the reference
(valid inputs, over-bound norms, `s2` lanes ≥ q, `s1`/hashed lanes ≥ q, short and long
calldata, wrong selector) matches on every case. It is also **not credited**, because

```
Z3 returned unknown on a path pair (return / return); not judged
```

(`pnp check research/submissions/norm512-prebiased.json`, and the same fail-closed verdict
from `scripts/verify_ratchet.py --local-dev`).

The cause is structural, not a tuning knob. The candidate issues 1,024 256-bit `MOD`
operations on expressions that must be related to the reference's `ADDMOD`-based
centering; the bit-level fallback (`SLICE_CONF_BUDGET = 2e6`, `UNFLAT_CONF_BUDGET = 4e6`)
is budget-limited and fail-closed, so `unknown` scores zero.

## 3. Cost model of checker-decidable centering

Only the per-lane centering differs between the undecidable candidate and the forms that
the checker accepts. Gas per lane, constants in memory (6 gas per constant load), measured
by `debug_traceCall` on `revm`:

| form | per-lane ops | gas/lane | verdict |
|---|---|---:|---|
| `MOD` + signed `SUB` (candidate) | 4 MLOAD, 4 PUSH1, AND, MOD, SUB, DUP1, MUL, ADD | 46 | undecidable |
| `ADDMOD` + reference two-`MUL` select | +3 loads/dups, ADDMOD 8, GT, 2 MUL, 2 SUB, ADD | 66 | decidable |
| conditional subtract + mask select | 2× (GT, `0 − cond`, `q AND mask`, SUB) | 55–73 | decidable (no division) |

The reference itself spends two `MUL`s per lane on the select, which is why the frontier
sits where it does.

Multiplying out: 1,024 lanes × (55..73) = 56,320..74,752, plus per-word overhead
(three SWAR range passes, three calldata loads, D/S2P pre-bias, loop) measured at
5,000–12,700 in the same harness. The decidable band is therefore roughly **62k–87k**,
while the qualifying ceiling is **69,404**. Reaching a rung needs the bottom of that band
(≈60 gas/lane with ≈4k overhead), which none of the three forms above reaches.

## 4. Why this is useful

- It tells a reader that the remaining 3,000-gas step on this target is not a scheduling
  problem: a kernel can be 17% cheaper and still score zero, and the decidable forms sit
  inside or above the ceiling.
- It isolates the lever that matters: a centering primitive that is both cheaper than
  `ADDMOD`+`MUL`-select and syntactically relatable to the reference expressions. A
  two-lane-per-`MUL` packing of the squares, or a mask form that the checker accepts as
  the same term, is the only visible way through.
- It gives the exact fail-closed text so future work can tell "wrong" from "undecided".

## 5. Reproduce

```
pnp check research/submissions/norm512-prebiased.json        # -> Z3 unknown
python3 - <<'PY'                                             # 59,784 gas on revm
# generator + model + fuzz live in ~/LYID-BOTS/pnp-ethpq/gen3.py, test4.py, analyze.py
PY
```

The candidate artifact is `research/artifacts/norm512-prebiased.json` on the branch
`rung/norm512-prebiased` of the contributor fork; it is deliberately not submitted.

## 6. Limits

- No impossibility proof. The band in section 3 is a cost measurement of three specific
  forms, not a lower bound over all decidable kernels.
- Gas figures are callee frame gas on `revm` Prague, excluding intrinsic cost.
- Only the local-dev checker was run to completion; the hosted preflight was not attempted
  because the local verdict is a deterministic fail-closed `unknown`.
