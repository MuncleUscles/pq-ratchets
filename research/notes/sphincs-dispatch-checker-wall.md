# Fixed-stride dispatch on sphincs-fors-wots-evm: 14,079 gas, structurally unprovable

## Summary

A fixed-stride WOTS block-dispatch kernel for `sphincs-fors-wots-evm` measures
**14,079** worst-case `exec_gas` at 10,065 code bytes, 2,958 below the credited
frontier (17,037) and 1,578 under the rung ceiling (15,657), and passes concrete
differential testing on the target corpus plus 70 random instances. The pinned
`evm-equivalence-v1` checker rejects it with

```
Unresolved symbolic jump target (not provably single-valued on its path)
```

because the dispatch target is derived from the key-dependent WOTS digit. The
rejection is structural rather than budget-limited: the checker does not merge
symbolic states, and any design that skips work based on the digit has a
data-dependent jump. Expression-preserving variants fare no better: a 16,323-gas
no-dispatch variant and a `MUL`-based select variant both return `Z3 returned
unknown`, so even the select arithmetic is not discharged. Together with the
open record (PR #448: a 15,313-gas offset-store design rejected on a symbolic
`MSTORE` offset; PR #514: preserving builds topping out near 16,848) the target's
rung window is closed under the pinned checker until hash-chain composition is
made visible to it.

## Target and gates

`sphincs-fors-wots-evm` (`exec_gas`, minimize): reference 138,223; credited best
17,037 (PR #5); `min_step_delta` 1,380; `hard_bound` 8,000. A rung needs a
measured `m` with `8,000 <= m <= 15,657` and a pin-matched equivalence proof.

## The dispatch kernel

The WOTS phase is 16 chains of `W-1 = 15` hash steps, each followed in the
reference design by a mask select of the chain value. The kernel lays out one
fixed-stride block per possible step (`WOTS_BLOCK = 47` bytes) and jumps
directly to block `dg`, where `dg` is the popcount of the 4-bit digit, so the
chain executes `15 - dg` hashes instead of 15 hashes plus 15 selects. Across 16
chains this replaces 240 hash-plus-select steps with `sum(15 - dg)` hash steps
(about 120 on typical witness digits) and removes the select entirely.

One stack-discipline detail matters for any reimplementation: each block must
consume the previous chain value with `PUSH1 64; MSTORE` and must not `DUP1`
first. A `DUP1` leaves one stale word per executed block, and the Merkle phase
then reads a shifted stack, which is a silent corruption rather than a revert.

## Measured result

- artifact: 14,079 gas, 10,065 bytes; `corpus_precheck: OK`; 70 random
  differential instances across seeds 777 and 2026, 0 fails.
- region split (opcode-level profiler): FORS 9,331, WOTS 3,101, Merkle 1,229,
  WOTS pk hash 159, forsPk 150, entry 109.
- credited 17,037 artifact (locally re-verified to pass the checker): FORS 9,511,
  WOTS 5,825, Merkle 1,286.

The dispatch removes 2,724 of the 5,825 WOTS gas; the remaining 180-gas FORS
difference comes from a cheaper selection of the FORS tree value.

## The checker wall

The pinned checker explores `JUMPI` paths by forking on the symbolic condition
and does not merge states, and a `JUMP` target must be provably single-valued on
its path. A popcount dispatch violates both requirements at once: the target
depends on calldata, and the fork tree is `16` branch points deep per chain.
The failure mode is therefore not "the proof timed out" but "the design is not
in the checker's language".

The same wall appears without jumps. A 16,323-gas variant that keeps the mask
select returned `Z3 returned unknown on a path pair (return / return); not
judged`, and a variant that replaces the 0/1 select with `MUL` returned unknown
as well. Since the checker canonicalises hash inputs before comparing them and
fails closed on `unknown`, even provably equal arithmetic rewrites of the select
are not discharged today.

## What a preserving design can buy

Two independent records agree on the size of the provable budget:

- PR #448: offset-store design at 15,313 gas, differentially exact, rejected on
  a symbolic `MSTORE` offset; the PR estimates the checker-safe budget at ~168
  against a 1,380 step.
- PR #514: preserving builds on this target top out near 16,848, i.e. 189 below
  the frontier, against the same 1,380 step.

The dispatch saving decomposes into the hash-skipping term (inherently
data-dependent) and the select-removal term (arithmetic). Only the second is in
principle provable, and the `MUL` experiment shows it is not provable in
practice under the current canonicalisation.

## What would open the target

1. A hash-chain composition lemma: `H^a(H^b(x)) = H^(a+b)(x)` for the modelled
   hash, plus path merging for dispatch on a popcount. The dispatch kernel is
   then provable by induction per chain, with no change to the artifact.
2. Or a revision of the target's `min_step_delta`/`hard_bound` budget: at 14,079
   the remaining margin to the 8,000 bound is 6,079 gas.

## Reproduce

- Build: generator with 47-byte WOTS blocks, dispatch target `47 * dg`,
  `dg = popcount(digit)`, one block per step index.
- Verify concretely: the target's local EVM harness, corpus precheck plus
  random instances (`seeds 777, 2026`).
- Verify symbolically: the pinned `evm-equivalence-v1` checker through the pnp
  tooling; the artifact is rejected at the first dispatch jump.
- The generator source and artifact are available from the author on request.

## Limitations

- 14,079 is the corpus worst case over the tested instances, not a formal bound
  over all inputs.
- "Unprovable" here means "not accepted by the pinned checker as of this
  snapshot", not unprovable in principle; the lemma in the previous section is a
  concrete route out.
- Region attributions come from an opcode-level profiler and may drift by a few
  gas at region boundaries.
- The 17,037 frontier, 15,313 and 16,848 figures are other contributors'
  measurements as reported in their artifacts and PRs, not re-derived here.
