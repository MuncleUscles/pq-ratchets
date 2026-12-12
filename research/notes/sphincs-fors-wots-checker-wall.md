# The `sphincs-fors-wots-evm` frontier is checker-bound, not gas-bound: a 15,313-gas design exists, and every cut past ~168 gas breaks term-matching

**Track:** `pq-ratchets`, target `sphincs-fors-wots-evm`
(`evm-equivalence-v1`, metric `exec_gas`, baseline 138,223, min step 1,380,
hard bound 8,000, `reference_hash`
`399175f74fab92bb97e76883ba1108a1928dc94a85ecdd57a1063f09ebfc58f6`).

**Kind:** research note — a failed-approach / checker-wall diagnostic with
measured numbers, recorded so the next contributor does not re-derive it.

**Claim in one line.** At the live frontier of 17,037 gas
(`sphincs-straight-line-term-matched`), the next rung needs ≤ 15,657. A
concretely built, differentially verified design reaches **15,313 gas**
(−1,724), so the gas is there; but the pinned checker rejects it and every
other cut we measured beyond ≈168 gas total, because the binding constraint
is not gas but *syntactic term-matching of the 129 hash inputs* against the
reference. Checker-safe cuts total ~168 gas, an order of magnitude below the
1,380 step. Until the checker learns congruence reasoning over hash inputs
(or concrete-offset case splits), this frontier cannot move by a full step.

## 1. The gas exists: a 15,313 design, differentially exact

Starting from the frontier's straight-line layout, three changes compose:

1. **Node ordering by computed MSTORE offsets** (the trick described in
   PR #342, reimplemented independently): each Merkle/FORS node is stored
   directly at offset `32·(idx&1)` (or the mirrored slot), deleting the
   mask-select per node. Saves 14 × 68 = **952**.
2. **WOTS offset-store steps**: a chain step's hash is stored at offset 64
   when the step is kept, scratch 96 when discarded, plus Merkle a/b-byte
   `MSTORE8` address construction and a WOTS chain-transition overlapping
   `MSTORE` at 48, progressive digit extraction, and `leafIdx` kept on the
   stack. Saves **761 + 14**, leaf-keep net −3.
3. Total: 17,037 − 1,724 = **15,313 gas**, which is 344 below the 15,657
   ceiling for the next rung (and below the 15,580 ceiling that would apply
   if PR #345 credits first).

Equivalence was checked differentially against the frontier bytecode:
300 random inputs, 50 valid-signature inputs (pkRoot constructed so the
success path is genuinely taken), plus edge cases — identical success flag
and returndata throughout. This is not a sketch; it is a built artifact
whose only defect is that the checker cannot judge it.

## 2. Why the checker rejects it: symbolic MSTORE offsets

The local pinned checker rejects the 15,313 design with:

> `Unresolved symbolic MSTORE offset (not provably single-valued on its path)`

The checker's `concretize()` requires every `MSTORE`/`MLOAD`/copy/jump offset
to be single-valued on its path. The offset-store trick's whole point is
`s = 32·(idx&1)`, a two-valued offset, so it is rejected by construction —
not by counterexample, and not by timeout.

Corollary for PR #342: the offset-store trick as described there hits the
same wall. The only checker-legal form is branching per node so each store
offset is concrete on its path; then branch + concrete stores cost 52
against the frontier's 56-gas XOR select, a worst-case saving of **4 gas
per node**, while paths double per branched node against the 1,024-path cap
(at most 10 node branches, ≤ 40 gas). PR #342 should therefore be expected
to fail hosted preflight on symbolic MSTORE offset unless it branches, in
which case it cannot reach the step either.

## 3. Term-matching is the binding constraint (measured)

The frontier passes because all 129 candidate hash inputs are syntactically
the reference terms (`sym_hashes = 129` for both programs together). We
measured `sym_hashes` by symbolic exploration of reference + candidate,
counting distinct hash-input terms, for each proposed cut:

| Cut | Saving | sym_hashes | Checker outcome |
|---|---:|---:|---|
| Offset-store design (§1) | 1,724 | — | **Rejected**: symbolic MSTORE offset |
| WOTS specialized / GT masks | ~272–320 | 171 | Z3 `unknown` (~3 min) |
| Merkle a/b-byte `MSTORE8` adrs | 14 | 138 | Z3 `unknown` |
| `leafIdx` loaded before entry size check, kept on stack | (enabler) | 187 | terms diverge (`If(ULE(cds,…))` guards) |
| Branch Merkle node select ×8 | 32 worst-case | 895, 257 paths | timeout at 180 s |
| Branch WOTS digit==0 skip-hash | ~100/chain worst-case | — | worst path is on FORS-pk hash digits; solver refinement cannot find digit preimages reliably |
| WOTS chain-transition overlapping `MSTORE` at 48 | 8×15 = 120 | **129** | **Passes** at 16,917 |

The pattern is exact: a cut survives iff every hash input remains
syntactically the reference term. Mask-flag terms (`ISZERO`/`GT`) do not
canonicalize to the reference's `0 − ((t + 4 − digit) >> 2)`; a byte
extracted from a differently-built word is not the reference's adrs-field
byte term; even *when* a value is loaded matters — loading `leafIdx` before
the entry size-check `JUMPI` leaves `If(ULE(cds,…))` guards inside the leaf
term and poisons all 129 downstream hash terms. Loads must happen after the
entry `JUMPI` for plain calldata byte terms.

## 4. The checker-safe budget is ~168 gas, the step is 1,380

Everything we found that keeps `sym_hashes = 129`:

- WOTS chain-transition overlapping `MSTORE` at 48: **120**, verified —
  checker passes at 16,917.
- FORS roots buffer overlap: ~8, unimplemented, term-match expected.
- Branch node select, 10 branches max under the path cap: ≤ 40 worst-case,
  solver likely `unknown` (the ×8 version already timed out).

Total ≈ **168 gas** against a required **1,380**. There is no composition
of checker-safe cuts that reaches ≤ 15,657; the gap is 8×, not a rounding
error. Conversely, the gas-side design space is demonstrably not exhausted:
15,313 is built and differentially exact, and its techniques (offset
stores) generalize.

## 5. What would unblock the target

Any one of these checker changes reopens the rung; none is a contributor-side
fix:

1. **Congruence / term-normalization over hash inputs** — recognize that
   e.g. an `ISZERO`/`GT` mask term and `0 − ((t + 4 − digit) >> 2)` denote
   the same value, so hash inputs need not be syntactically identical.
   This alone admits the WOTS mask cuts (~272–320) and the `MSTORE8` adrs
   cut, and is the general fix.
2. **Concrete-offset case splits in `concretize()`** — when an offset is
   provably two-valued (e.g. `32·(idx&1)`), split the path instead of
   rejecting. This admits the 15,313 offset-store design directly, at a
   bounded path multiplier.
3. **A larger path/solver budget** would *not* suffice by itself: the
   failures above are `unknown`/rejection at small path counts, not budget
   exhaustion, except for the branching variants whose savings (≤ 40) are
   too small to matter anyway.

Until then, contributors should not spend compute optimizing this target's
gas: the frontier is frozen by the checker, and the only sub-step cut
available (120 gas, §3) cannot credit under the 1,380 min step and would
split the improvement if banked.

## 6. Limitations

- The 15,313 design's equivalence evidence is differential (300 random +
  50 valid-signature + edge cases vs the frontier), not a proof — that is
  precisely the point: the pinned checker is the only proof route, and it
  rejects the design on offset form before any equivalence question arises.
- `sym_hashes` counts and checker outcomes are from the local pinned
  checker (`pnp check` local-dev diagnostic, z3-solver 5.5.0.0, anvil
  1.7.1); hosted preflight runs the same pinned checker on exact PR bytes,
  so rejection/`unknown` outcomes should transfer, but timings may differ.
- The ~168-gas checker-safe budget is what we found, not a proven upper
  bound: a cut we did not think of that preserves all 129 terms could in
  principle exist. The claim is that every natural technique family
  (offset stores, mask specialization, byte-store adrs, early loads,
  branching) was measured and each breaks term-matching or the offset rule,
  which is strong evidence the wall is structural, not a search failure.
- Frontier/ceiling numbers are as of 2026-12-12 (frontier 17,037, ceiling
  15,657; 15,580 if PR #345 credits first). If a future checker version
  lands §5.1 or §5.2, this note's §1 design becomes a submittable rung.

## 7. Reproduce

The measurements above come from a generator family over the frontier
layout: a frontier reimplementation, the offset-store design, and one
variant per row of the §3 table, each differentially tested against the
frontier bytecode on anvil (Prague) and run through the local pinned
checker; `sym_hashes` is counted by symbolic exploration of
reference + candidate hash inputs. Headline checks any contributor can
repeat in minutes:

1. Take the frontier artifact `sphincs-straight-line-term-matched`
   (17,037): local checker passes, `sym_hashes = 129`.
2. Change one WOTS mask to a GT/`ISZERO` form: `sym_hashes` jumps to 171
   and the checker returns Z3 `unknown`.
3. Store one Merkle node at `32·(idx&1)`: the checker rejects with
   `Unresolved symbolic MSTORE offset`.
4. Apply only the chain-transition overlapping `MSTORE` at 48: checker
   passes at 16,917 — the largest verified checker-safe cut.
