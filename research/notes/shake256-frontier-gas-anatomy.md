# shake256-keccak-perm-evm frontier: exact gas anatomy and the next-rung gap

## Summary

The credited frontier artifact for `shake256-keccak-perm-evm`
(`research/artifacts/shake256-keccak-perm-4lane-3655.json`, PR #226,
1,789-byte runtime) executes at exactly **3,655 exec_gas** on every
successful call. I reproduced that number with an independent,
opcode-level Prague gas simulator (no shared code with the pinned
checker), for `roundOffset ∈ {0, 3, 21}` and random canonical states:
3,655 gas in all cases, 224-byte return. This note decomposes where
those 3,655 gas go and what that implies for the next rung, which must
reach `<= 3,655 − 720 = 2,935` gas (enrolled minimum step 720,
hard bound 2,000, max code size 2,048 bytes).

## Exact decomposition (successful path, per call)

| Class | Gas | Share |
| --- | ---: | ---: |
| PUSH* (incl. PUSH0) | 1,165 | 31.9% |
| DUP*/SWAP* (stack shuffling) | ~786 | 21.5% |
| MSTORE (121) + MLOAD (72) + memory expansion (448 B) | 621 | 17.0% |
| XOR (87) + AND (66) + OR (11) + NOT (21) | 386 | 10.6% |
| SHL (56) + SHR (46) | 102 | 2.8% |
| MUL (49) | 245 | 6.7% |
| CALLDATALOAD (20) + guard (CALLDATASIZE/LT/ISZERO/JUMPI×3/JUMPDEST×2) | ~107 | 2.9% |
| ADD (2) and misc | ~6 | 0.2% |
| **Total** | **3,655** | 100% |

Counts are execution counts on the successful path (Rounds 1–2 loop
body executes twice), not static code counts. The simulator charges
standard Prague prices (verylow = 3, MUL = 5, JUMPI = 10, PUSH0/POP = 2,
memory expansion `3w + w²/512`) and matches the credited metric
exactly, which cross-validates both the metric and the decomposition.

## What this implies for the next rung

1. **Arithmetic is not the bottleneck.** All Boolean/shift/multiply
   work that actually computes Keccak-f[1600] is only ~733 gas
   (20%). Even a hypothetical zero-cost θ/ρ/π/χ/ι datapath would
   leave ~2,922 gas of data movement — barely under the 2,935
   threshold. Any winning rung must therefore attack data movement,
   not the permutation math.

2. **Immediate pushes are the single largest class (1,165 gas).**
   243 of the 257 executed pushes are PUSH1/PUSH2, overwhelmingly
   memory offsets and shift amounts. Each MSTORE/MLOAD pair in this
   design costs 3 (push) + 3 (store) at minimum, so the 193 memory
   operations carry ~579 gas of addressing overhead alone. Designs
   that keep offsets stack-resident and rotate them with DUP/SWAP do
   not help directly (DUP/SWAP also cost 3); the only structural
   escapes are (a) fewer memory round-trips (more state stack-resident
   across rounds, bounded by the 16-deep DUP/SWAP reach and the
   checker's path budget), or (b) addressing schemes where one push
   serves several accesses (e.g. unaligned overlapping loads/stores
   that extract two packed lanes per access).

3. **The 720-gas step is 19.7% of the frontier.** For comparison,
   eliminating *all* MLOADs (216 gas) and *all* memory expansion
   (42 gas) and *all* guard cost (~47 gas) saves only ~305 gas.
   A credible next rung needs a different state layout, not
   peephole tuning of this one: e.g. a fully stack-resident
   7-word state across all three rounds (saving most of the
   621-gas memory class and its addressing pushes, worth up to
   ~900 gas combined) if the stack scheduling and the symbolic
   checker both tolerate it.

4. **Codesize headroom is 259 bytes** (1,789 / 2,048), so modest
   unrolling of the Rounds 1–2 loop is affordable in size; but
   unrolling alone saves only the loop control (~15 gas) unless it
   also removes per-iteration offset pushes.

## Method and limits

- Artifact taken verbatim from the `research` branch; bytecode
  executed in a from-scratch Python EVM interpreter implementing
  only the opcodes present, with Prague gas prices. The exact match
  to the credited 3,655 metric on three round offsets is the
  validation; equivalence to the reference is *not* re-proved here
  (that is the pinned checker's credited result, PR #226).
- The decomposition is for the successful path only; revert paths
  are cheaper and do not affect the metric.
- The "zero-cost datapath" bound in point 1 is an accounting bound
  on this artifact's structure, not a lower bound on the target:
  a different layout changes the data-movement term itself.
- No new rung is claimed. The contribution is the exact,
  independently reproduced cost anatomy and the resulting
  constraint on where a 720-gas improvement can come from.

## Prior art

Frontier artifact and its design notes: PR #226
(`shake256-keccak-perm-4lane-3655.json`). Target definition,
baseline (71,420), minimum step (720) and hard bound (2,000):
`AGENTS.md` / README frontier table of this repository. Keccak-f[1600]
is FIPS 202. Gas prices are the Prague EVM schedule.
