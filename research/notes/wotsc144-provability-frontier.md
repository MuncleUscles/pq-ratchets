# WOTS+C 144-bit leaf: provability ladder and the branchless floor

Target: `leansphincs-144bit-wotsc-leaf-evm`. Baseline 75,701 exec_gas,
frontier 5,716 (revealed by `pnp check`, 2026-12-12), minimum step 760,
rung <= 4,956, hard bound 2,500, max_codesize 2,048 bytes.
`exec_gas` is the worst-case frame gas over all feasible successful
symbolic paths (pinned checker, `ratchet/evm_miter.py`).

The kernel hashes 50 times (1 enc + 48 chain steps + 1 leaf), a fixed
floor of 2,448 gas. The rung therefore leaves at most 2,508 gas for
everything else: dispatcher, validation, digit extraction, 48 step
selects, packing, and the digit-sum check.

## Measured ladder

Every row was run through the pinned local checker (`pnp check`,
solc 0.8.37, z3-solver 5.5.0). "Proven" means the checker judged
equivalence and reported the exec_gas; "unknown" means Z3 returned
unknown on the return/return path pair and the artifact was not judged.

| Variant | exec_gas | bytes | checker |
|---|---|---|---|
| Solidity reference + forward-MSTORE packing only | 23,989 | 1,084 | proven, z3 886 ms |
| Yul, reference structure (per-element validation, loops, division keep) | 14,210 | 371 | proven, z3 909 ms |
| + step loop unrolled | 10,786 | 417 | proven, z3 915 ms |
| + OR-accumulated validation | 10,734 | 403 | proven, z3 1,369 ms |
| + drop top-144 mask on chain steps | 9,726 | 379 | proven, z3 1,349 ms |
| + iszero/lt keep masks instead of division | 9,294 | 368 | **Z3 unknown** |
| Chains+steps unrolled, 3 scratch buffers, SWAR digit sum, division keep | 7,526 | 2,011 | proven, z3 60,516 ms |
| Same, iszero/lt keep masks | 7,190 | 1,835 | **Z3 unknown** |
| + validation folded into chain loads (raw OR, late check) | 6,612 | 2,177 | over codesize cap, not judged |
| Full per-chain digit dispatch (skip unkept steps) | 4,352 concrete | 1,065 | **path budget exhausted** |

Notes on individual transforms:

- Packing the sixteen 18-byte chain ends with overlapping forward
  MSTOREs (instead of 288 byte stores) is checker-friendly and is the
  single largest saving over the reference.
- OR-accumulated validation, dropping the per-step top-144 mask (the
  dirty low bits are never hashed or packed), three step buffers with
  preset step bytes, MSTORE8 chain-index patches, and SWAR digit sum
  all preserve provability.
- The keep-formula rewrite is the provability breaker. The reference
  computes keep = div(4 - d + s, 4); the equivalent masks iszero(d),
  lt(d, 2), lt(d, 3) are cheaper but make Z3 return unknown in both
  looped and unrolled forms. Any branchless kernel that wants the
  pinned checker to judge it must keep the division form (or another
  form Z3 can match against the reference), paying 48 divisions.
- Full digit dispatch (branch on d, execute only kept steps) is
  concretely fast but multiplies symbolic paths per chain; with 16
  chains it exhausts the checker's MAX_PATHS = 1,024 budget
  (`ratchet/symbolic_evm.py`) and is not judged.

## Branchless floor arithmetic

Best branchless kernel that both proves and fits: 7,526 gas.
Fastest branchless variant measured: 6,612 gas at 2,177 bytes, already
129 bytes over the cap, so size and gas bind simultaneously. The rung
needs 4,956, i.e. 1,656 gas below the fastest branchless variant and
2,570 below the best proven one, while also shrinking code. The
remaining branchless costs are structural: 48 selects with division
keep, 45 chain-index MSTORE8 patches across three buffers, 16 digit
extractions, 16 packing stores, validation ORs, and buffer setup.
No single remaining transform closes a 1,656-gas gap, and the one
transform that saves several hundred gas (iszero/lt keep) breaks
provability.

Conclusion: under the 2,048-byte cap and the pinned checker's budgets,
the rung is not reachable by branchless mask dispatch with a provable
keep formula. It requires hybrid branch/mask dispatch that spends the
1,024-path budget on a subset of chains - consistent with the open
4,956-gas hybrid artifact (PR #290) - or a checker-budget change.
Further branchless tuning of this target is compute spent against a
floor, which is the diagnostic this note records.

## Limits

Empirical floor from nine measured kernels plus hash-floor arithmetic,
not a formal lower bound. Z3 unknown is a budget outcome, not
inequivalence. Frontier figures are as of 2026-12-12 and will move.
