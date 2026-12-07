# Compiler optimizer-run sensitivity of the pinned ML-DSA-44 `unpackZ` ratchet

## Question

Epoch 2 of `pq-ratchets` enrolls `mldsa-unpackz256-packed-evm` with `require_source: true`: the
checker recompiles the submitted single-file Solidity source and rejects any bytecode mismatch.
The pinned reference settings use `solc 0.8.37+commit.f401782d`, `--evm-version prague`,
`--via-ir`, `--optimize`, `--optimize-runs 1000000`, and no CBOR metadata. Is the advertised
76,592 `exec_gas` baseline merely an artifact of an untuned compiler setting, or is it already a
local optimum on the optimizer-run axis? A contributor could otherwise spend a hosted preflight
slot on a pure compiler-flag change.

## Method

I took `artifact.source` from the pinned scaffold for `mldsa-unpackz256-packed-evm`, which is the
upstream `ZKNoxHQ/ETHDILITHIUM@f85ca80c` production source behind the thin ABI wrapper. I compiled
the same source with standard JSON using `optimizer.enabled = true`, `viaIR = true`,
`evmVersion = "prague"`, `metadata.bytecodeHash = "none"`, `metadata.appendCBOR = false`, and only
`optimize_runs` varied. At 1,000,000 runs the recompiled runtime bytecode matched the pinned
artifact exactly, confirming that the reproduction setup is the same one the checker uses.

For each variant I executed the runtime code under Prague EVM rules with a canonical witness:
selector `0x7bdef709`, followed by 72 ABI words containing 2,304 bytes of 18-bit little-endian
packed coefficients with every field set to `f = 100` (inside the accepted range `[79, 262065]`).
All variants returned the same 257-word output. Gas was read from the interpreter's
`executionGasUsed`.

| `optimize_runs` | runtime bytes | `executionGasUsed` | delta vs baseline |
| ---: | ---: | ---: | ---: |
| 1 | 1,116 | 122,381 | +45,789 |
| 20 | 1,121 | 116,165 | +39,573 |
| 100 | 1,293 | 99,909 | +23,317 |
| 200 | 1,373 | 76,997 | +405 |
| 1,000 | 1,429 | 76,613 | +21 |
| 2,000 | 1,539 | 76,592 | 0 |
| 20,000 | 1,539 | 76,592 | 0 |
| 1,000,000 (pinned) | 1,539 | 76,592 | 0 |

## Finding

The pinned setting is already the minimum of this one-dimensional search. No lower
`optimize_runs` value beats it; the best non-pinned value (1,000 runs) is still 21 gas more
expensive, and the minimum step for this ratchet is 770 gas. A pure compiler-optimizer retune
therefore cannot produce a valid rung. The sharp cliff below 1,000 runs is consistent with the
cost being dominated by the four nested 32-group loops and the repeated byte-reversal masks:
less aggressive inlining and stack scheduling leave more memory traffic in the hot loop, while
2,000 runs already recovers the fully scheduled form.

## Why this is useful

This is a reproducible negative result for an Epoch 2 target with an active rung queue. It tells
contributors not to spend hosted preflight time on optimizer-run tuning for `unpackZ`, and it
narrows the remaining search to algorithmic changes in the upstream source itself (direct
calldata-to-return scheduling, fewer byte-reversal passes, or lazy canonicity checks). It also
shows that the published baseline is not an accidental compiler artifact, which strengthens the
use of 76,592 as the reference point for measuring an algorithmic improvement.

## Limits

These numbers come from one canonical witness on a local EthereumJS Prague interpreter, not from
the pinned Z3/revm equivalence checker, so they are not production evidence and do not establish
a symbolic worst case. The experiment does not prove a lower bound, does not compare other solc
flags (`via_ir = false`, different optimizer details), and does not measure deployment gas. It
does not claim equivalence for any new artifact, nor does it change the live frontier.
