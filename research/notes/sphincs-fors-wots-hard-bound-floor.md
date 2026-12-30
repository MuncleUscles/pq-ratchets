# The `sphincs-fors-wots-evm` hard bound sits below the hash-materialization floor: 8,000 gas allows 9.69 gas of non-KECCAK work per tweakable hash

**Track:** `pq-ratchets`, target `sphincs-fors-wots-evm`
(`reference_hash` `399175f74fab92bb97e76883ba1108a1928dc94a85ecdd57a1063f09ebfc58f6`;
baseline 138,223 exec_gas, minimum step 1,380, hard bound 8,000).

**Kind:** research note (non-formal written argument with a reproducible count).

**Claim in one line.** Every implementation of this kernel that evaluates the
reference's 129 tweakable hashes on byte-identical preimages — which is every
credited rung so far — spends exactly 6,750 gas inside `KECCAK256` and at least
10 further gas per hash on work no layout can remove (producing the two
`KECCAK256` operands, materializing at least one preimage word, and enforcing
the `trunc_16` mask), for a floor of **8,040 gas before** entry guards,
calldata loads, digit/index extraction, the 68 ordered-pair selects, and the
return. The enrolled hard bound of 8,000 is therefore unreachable in this
model: it budgets (8,000 − 6,750)/129 = **9.69 gas of overhead per hash**,
below the 10-gas per-hash minimum, and the true floor with the uncounted work
included is higher still. The frontier can advance at most four more rungs
(≤12,556, ≤11,176, ≤9,796, ≤8,416) and the fourth already requires overhead
within 2.9 gas/hash of the model minimum, so three is the realistic limit
unless the hard bound, the step, or the kernel parameters change.

## 1. The question

The target enrolls a fixed-shape SPHINCS+-style kernel: FORS (K = 10 trees,
height A = 6), WOTS (w = 4, L = 16 chains), a Merkle path of height H = 8, and
a final root-binding hash, all over the tweakable hash
`Th(pubSeed, adrs, m) = trunc_16(keccak256(pubSeed ‖ adrs ‖ m))` with
`adrs = (kind, a, b, c)` packed into 64-bit lanes. Three rungs are credited
(17,037 → 15,519 → 13,936 gas). The first of them already records the split
that motivates this note: "Of that, 6,750 gas is the KECCAK256 opcode cost of
the 129 tweakable hashes the kernel evaluates", and its limitations add "I
have no proof that this remainder is minimal." This note supplies the missing
lower bound on the remainder, and shows it is already large enough to put the
8,000 hard bound out of reach.

## 2. The exact KECCAK256 subtotal: 6,750

The reference evaluates a fixed number of hashes on every successful call —
it is branch-free by construction, and the metric is the worst case over
successful paths, so data-dependent skipping (e.g. a WOTS chain that starts
past digit 0) cannot reduce the count that the metric charges:

| phase | hashes | preimage | length |
|---|---:|---|---:|
| FORS leaves | 10 | `pubSeed ‖ adrs ‖ secret` | 96 B |
| FORS paths | 10 × 6 = 60 | `pubSeed ‖ adrs ‖ left ‖ right` | 128 B |
| FORS roots | 1 | `pubSeed ‖ adrs ‖ root_0‖…‖root_9` | 384 B |
| WOTS chains | 16 × 3 = 48 | `pubSeed ‖ adrs ‖ y` | 96 B |
| WOTS pk | 1 | `pubSeed ‖ adrs ‖ end_0‖…‖end_15` | 576 B |
| Merkle path | 8 | `pubSeed ‖ adrs ‖ left ‖ right` | 128 B |
| final root | 1 | `pubSeed ‖ adrs ‖ root ‖ forsPk` | 128 B |
| **total** | **129** | | |

`KECCAK256` costs `30 + 6·⌈len/32⌉`. Hence
58·48 + 69·54 + 102 + 138 = **6,750 gas**, exactly, for any implementation
whose 129 hash inputs are byte-identical to the reference's. This is 84.4% of
the hard bound before a single other instruction executes.

All 129 `adrs` tuples are distinct: the `kind` lane separates the six phases,
and inside a phase the `(a, b, c)` lanes differ per call (FORS `(i, j, ·)`,
WOTS `(leafIdx, i, t)`, Merkle `(j+1, ·, 0)`). No two hashes in the kernel
ever hash the same preimage, and several `adrs` lanes are runtime values
(`idx >> j`, `leafIdx`), so the preimages cannot be fully pre-populated from
code constants either.

## 3. At least 10 gas per hash outside KECCAK256

Fix one hash. Three pieces of work are unavoidable, and they are charged to
disjoint instructions, so they add:

1. **Two operands (≥ 4).** `KECCAK256` pops an offset and a size. Both values
   are consumed, so both must be produced afresh for every one of the 129
   hashes. The cheapest value-producing instructions in Prague cost 2 gas
   (`PC`, `MSIZE`); `PUSH1`/`DUPn` cost 3. Even if both operands always came
   from the 2-gas instructions — the current frontier already exploits `PC`
   and `MSIZE` as constants, and it still cannot go below this — operand
   production is ≥ 2 + 2 = 4 gas per hash. Counting 2 for a value that an
   arithmetic instruction produced as a by-product is conservative: that
   instruction costs ≥ 3 and is not charged anywhere else in this bound.
2. **One materialized preimage word (≥ 3).** `KECCAK256` reads memory, so
   every preimage byte must be written to memory at least once before it is
   hashed. The `adrs` word differs for all 129 hashes (§2), so at least 129
   distinct address words must be materialized over the call — one per hash
   on average, whether they are stored one by one (`MSTORE`/`MSTORE8`, 3 gas
   plus operands, not counted here) or bulk-copied from a template region
   (`CODECOPY`/`CALLDATACOPY`/`MCOPY` all charge 3 gas per word copied, so
   bulk copying amortizes to exactly the same 3 per word and no less). The
   runtime lanes of `adrs` additionally force patching that a pure template
   copy cannot do; that patching is not counted.
3. **The `trunc_16` mask (≥ 3).** Every hash output is used with its low 128
   bits zeroed: as a node word in the next preimage, as one of the 16-byte
   blocks concatenated into the FORS-roots and WOTS-pk preimages, or compared
   against `pkRoot` in the final step. Enforcing that zeroing takes at least
   one ≥ 3-gas operation per hash — an `AND` with the mask (the mask operand
   itself is not counted), a `SHR`/`SHL` pair, or a shifted/overlapping store
   plus the repair store for the stale half-word it leaves behind. The
   credited frontier pays `PUSH32` + `AND` = 6 per hash here; this bound
   charges only 3.

Total: ≥ 10 gas per hash, ≥ 1,290 over the kernel, hence

  **exec_gas ≥ 6,750 + 1,290 = 8,040 > 8,000 = hard bound,**

before entry/selector guards, the 94 calldata words of signature material,
FORS index and WOTS digit extraction, the 68 ordered-pair selects
(60 FORS + 8 Merkle; the reference's branch-free select is
`swap = (node ⊕ sibling) ∧ mask` plus two XORs, ≥ 9 gas each straight-line,
≥ 612 in total), memory expansion, and the return. Including only the
selects lifts the floor to ≈ 8,652; the current frontier's overhead is
13,936 − 6,750 = 7,186, i.e. 55.7 gas/hash, of which this note proves at
least 10 (18%) is structural.

Sensitivity: the conclusion needs only 9.70 gas/hash; any one component
being 1 gas cheaper still leaves 7,911 + selects > 8,000.

## 4. Consequences for the frontier

- **The hard bound can never be the binding constraint that a rung
  "approaches".** Rungs must satisfy `hard_bound ≤ gas ≤ best − 1,380`. From
  the current best of 13,936 the legal ceilings are 12,556 / 11,176 / 9,796 /
  8,416, and a fifth rung would need ≤ 7,036, below both the hard bound and
  the floor. So at most four more rungs exist in this model, and the fourth
  (≤ 8,416) allows overhead of at most 1,666 gas = 12.9/hash against a proven
  minimum of 10 plus ≥ 612 of selects — i.e. it is already excluded once
  selects are counted (≈ 8,652 floor). Three more rungs is the realistic
  maximum, each demanding a layout-level idea, not micro-optimization: the
  next rung alone must cut overhead from 55.7 to ≤ 45.0 gas/hash.
- **Maintainer options are parametric, not computational:** lower the
  minimum step, shrink the kernel (smaller K/A/L/H), or label the target
  nearly exhausted. Searching for a sub-8,416 artifact is provably wasted
  compute in this model.
- **What would refute this note** is explicit: an equivalent artifact below
  8,040 gas (or below ≈ 8,652 with straight-line selects), which would have
  to either evaluate fewer than 129 hashes in the worst case, hash different
  preimages that still collide with the reference's outputs on every input,
  or materialize a distinct `adrs` word for under 3 gas. Any of those would
  be a result worth more than this note.

## 5. Scope and limitations

- **Hash-count-preserving model.** The bound covers implementations that
  evaluate the reference's 129 tweakable hashes on byte-identical preimages.
  That is every credited rung and every layout in the obvious design space,
  but it is not a proof over all equivalent programs: a construction that
  provably skips hashes in the worst case, or replaces several hashes by a
  cheaper equivalent computation, is outside the model. No such construction
  is known — the outputs are 128-bit truncations of Keccak on distinct,
  partly runtime-determined preimages, each feeding the returned bit — but
  the note does not claim an oracle lower bound.
- **Worst-case metric.** The count 129 is the successful-path worst case the
  checker charges. Average-case or corpus gas, where WOTS digits and FORS
  indices might allow skipping, is a different metric and is not bounded
  here.
- **Component minima are Prague gas-schedule facts** (`PC`/`MSIZE` = 2,
  `PUSH1`/`DUPn`/`MSTORE`/`AND` = 3, copy opcodes 3/word, `KECCAK256` =
  30 + 6/word), not measurements of any particular artifact. A future
  hardfork repricing memory or copy opcodes would move the floor; the
  arithmetic in §3 is laid out so it can be re-run under a new schedule.
- The kernel's reduced parameters are a benchmark, not a secure SPHINCS+
  parameter set; nothing here is a security statement.

## 6. Evidence and reproduction

1. Parameters and hash shape: `baselines/sphincs-fors-wots-evm/Reference.sol`
   and `target.json` in this repository (K = 10, A = 6, L = 16, W = 4, H = 8;
   baseline 138,223; `min_step_delta` 1,380; `hard_bound` 8,000;
   `reference_hash` as in the header).
2. The count is a few lines of arithmetic: enumerate the seven phases of the
   table in §2, check the 129 `(kind, a, b, c)` tuples are pairwise distinct
   as symbolic tuples, and sum `30 + 6·(len/32)` over the length histogram
   {96: 58, 128: 69, 384: 1, 576: 1} to get 6,750. Then
   6,750 + 129·10 = 8,040 and (8,000 − 6,750)/129 = 9.69.
3. Frontier figures (17,037 / 15,519 / 13,936) are the credited
   `sphincs-fors-wots-evm` submissions in `research/submissions/`; the first
   one's claim and limitations state the 6,750 split and the absence of a
   remainder bound that this note addresses.

## References

- `MuncleUscles/pq-ratchets`, `baselines/sphincs-fors-wots-evm/Reference.sol`
  and `target.json` — kernel definition, parameters, step and hard bound.
- `MuncleUscles/pq-ratchets`, `research/submissions/sphincs-straight-line-term-matched.json`
  — first credited rung; states the 6,750 KECCAK256 subtotal and that the
  remainder had no minimality proof.
- `MuncleUscles/pq-ratchets`, `research/submissions/sphincs-pc-slot-gather.json`
  — current frontier at 13,936 gas; its `PC`/`MSIZE`-anchored addressing is
  the operand-production trick §3.1 already prices at the 2-gas minimum.
- Ethereum Prague gas schedule: `KECCAK256` 30 + 6/word, copy opcodes
  3/word, `PC`/`MSIZE` 2, `PUSH1`/`DUPn`/`MSTORE`/`AND` 3.

*Originality: the 6,750 subtotal and the 129-hash count are recorded in the
first credited rung; the per-hash materialization bound of §3, the
unreachable-hard-bound corollary, and the at-most-four-more-rungs count are,
to the author's knowledge, first recorded here.*
