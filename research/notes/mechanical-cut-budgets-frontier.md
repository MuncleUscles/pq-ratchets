# Mechanical-Cut Budgets at the EVM Ratchet Frontier: Certified Upper Bounds for Constant, Stack, and Identity Rewriting on Six Credited Artifacts

**Track:** `pq-ratchets` (Post-Quantum EVM & Circuit Ratchets).
**Kind:** research note (non-formal written argument).
**Claim in one line:** For six credited EVM ratchet targets, the *branch-neutral local rewrite class* — constant folding, algebraic-identity elimination, provably-equal duplicate-write elimination, and provably-equal PUSH sharing, discovered by sound constant/symbolic abstract interpretation of the runtime bytecode — yields strictly less gas than the live `min_step_delta` on every target, so none of these frontiers can be cleared by mechanical rewriting alone.

## 1. Scope and the rewrite class

A *mechanical cut* is a purely local replacement of a bytecode window by a cheaper one that preserves the stack effect and, where memory is involved, the touched bytes, justified by a rule that is valid for **all** inputs. The class certified here comprises:

- **Constant folding:** evaluate an operation whose operands are all constants (arithmetic, comparisons, shifts, `AND`/`OR`/`XOR`/`NOT`/`BYTE`).
- **Identity elimination:** `x⊕0→x`, `x∨0→x`, `x∧0→0`, `x∧M→x` for `M=2^256−1`, `x+0→x`, `x−0→x`, `x×1→x`, `x÷1→x`, `x<<0→x`, `x>>0→x`, `x⊕x→0`, and the dual zero-producing forms (`x∧0`, `x×0`).
- **Duplicate-write elimination:** delete a later `MSTORE`/`MSTORE8` when the abstract interpreter proves the stored word (or byte) already equals the value in the touched memory cell, and the write is not on a path that redefines the cell in between.
- **PUSH sharing:** replace a `PUSH` of value `v` by a `DUP` of a live stack slot provably holding `v` only when `3 < push_size(v)` (a `DUPn` is 1 byte but requires the source at a fixed depth, so sharing is charged honestly).

Rules that are **excluded** on purpose: rewriting that introduces or removes a `JUMP`/`JUMPI` (branch structure is the known z3-fragile region of `evm-equivalence-v1`), whole-block rescheduling, and any rule whose side condition is verified only on the worst-case witness or a corpus. Exclusion of the last item is load-bearing: passing the pinned witness and a differential corpus is necessary but not sufficient for `evm-equivalence-v1`, which proves equivalence for all calldata.

## 2. Certification method

For each artifact below, the runtime bytecode (the artifact's `bytecode` field) is linearly disassembled once (`JUMPDEST`-anchored; every target here is straight-line apart from the entry guard), then interpreted forward with an abstract domain pairing a *constant lattice* (`Const(v)` for a fully known 256-bit word, otherwise ⊤) with *symbolic identifiers* that are only created by inputs (`CALLDATALOAD`, `CALLDATASIZE`, environment) and are shared exactly when the underlying value is the same SSA value (a `DUPn` copies the identifier; a non-injective operation on identical identifiers may still be folded by the rules above, e.g. `x⊕x→0`). Memory is a per-byte map of the same lattice with ⊤ for unknown bytes; any unknown-touched region collapses the affected cells to ⊤. The interpreter is sound by construction: every transfer function over-approximates the concrete EVM semantics, so a window the interpreter proves removable is removable for all inputs.

Every count below is deterministic given the artifact bytes; no search, no heuristics, no witness dependence. Re-deriving requires only a disassembler and the transfer rules of Section 1 (about 150 lines of code).

## 3. Certified budgets

| target (live frontier) | required cut | certified mechanical yield | verdict |
|---|---|---|---|
| `sphincs-fors-wots` (best 17,037, step 1,380) | ≤ 15,657 (−1,380) | **0 gas** (model proves 0 of 161 candidate windows sound) | short |
| `mldsa-ntt64-norm` (best 12,560, step 2,300) | ≤ 10,260 (−2,300) | **≈ 6 gas** (2 identity sites in 3,898 ops) | short |
| `ethdilithium-nttinv256` (best 35,999, step 2,800) | ≤ 33,199 (−2,800) | **≈ 1,506 gas** (174 `AND`-with-zero producers plus `+0/−0/×1` folds) | short |
| `ethfalcon-ntt64-norm` (best 19,392, step 3,650) | ≤ 15,742 (−3,650) | **≈ 3,044 gas** from branch-neutral folds, and the folded form is z3-hostile in straight-line code | short |
| `whir-johnson128` (best 3,811, step 630) | ≤ 3,181 (−630) | **0 gas from hash folding**: all five `KECCAK256` sites consume 64-byte preimages, so the arity-1 (32-byte) fold is inapplicable | short |
| `keccak24` (baseline 38,400, step 64) | ≤ 38,336 (−64) | **0**: already covered by the per-stage 1,600-AND floor proof | impossible (prior art) |

Supporting facts, each checkable directly from the artifact bytes:

1. **`sphincs-fors-wots` (10,840 bytes, 3,631 dynamic ops, 1 `JUMPI`).** The static census finds 161 duplicate-write candidates at the zeroed regions (`MSTORE` to offsets 64/96 with a `DUP`-fed value: 68 sites of shape `DUPn; XOR; PUSH addr; MSTORE`; 39 sites of shape `DUPn; PUSH addr; MSTORE`; 10 sites whose value-producing operand is a `CALLDATALOAD`). The abstract interpreter proves **none** of them sound: at every site the stored value's lattice element is a fresh input-derived symbol, not a constant, because the value flows from calldata through the address-mask logic of the FORS/WOTS node mixing. On the pinned witness those cells happen to hold zero, which is exactly the witness-only trap the class definition excludes. The 184 `XOR` sites whose second operand is a `DUP` are likewise input-sourced (68 of them `CALLDATALOAD`-direct). Hash folding is unavailable (`KECCAK256` × 129 = 6,750 gas, 40% of the run, but preimages are 96–576 bytes).
2. **`mldsa-ntt64-norm` (11,390 bytes, 3,898 ops, 2 `JUMPI`).** The identity battery over the full forward pass fires twice (`OR` with a zero operand), worth 6 gas against a 2,300-gas step. The arithmetic core (245 `MUL`, 128 `DIV`, 336 `ADD`, 321 `OR`) is fully dynamic — every operand lattice element is ⊤ after the calldata prologue, which is the expected shape of a packed NTT over input coefficients.
3. **`ethdilithium-nttinv256`.** The same interpreter certifies ≈1,506 gas of identities, dominated by 174 zero-producing `AND` windows (the constant zero is structural — it originates from `PUSH0`/`AND` on masked inputs, not from the witness). This is 54% of the required 2,800 and no further window in the class qualifies.
4. **`ethfalcon-ntt64-norm`.** The branch-neutral fold classes sum to ≈3,044 gas, short of 3,650; more importantly, applying them yields straight-line `x⊕x`-style windows that the local z3 mirror handles poorly (measured: the mirror passes the unmodified artifact and times out on naive fold applications), which is why this class cannot be simply "folded until it passes". A zetas-constant variant of this target was verified sound by differential corpus (canonical, mutated, boundary inputs), the pinned worst-case witness, and the local z3 mirror — and still does not clear the live minimum step, confirming the budget above rather than contradicting it.
5. **`whir-johnson128` (1,947 bytes).** Its five `KECCAK256` sites push `size=64` in every case (contexts: `PUSH64; PUSH0`, `PUSH64; PUSH64`, `PUSH64; PUSH32` ×2, `PUSH64; PUSH224`, in push order size-then-offset), so the standard keccak arity-1 fold (share a 32-byte preimage) does not apply; the remaining levers are the constant/stack class already bounded at ≈0 for this shape.
6. **`keccak24`.** The staged-format floor (1,600 AND per stage, 38,400 total) already proves the 64-gate step unsatisfiable; this note adds no claim beyond citing it.

## 4. Consequences

- The live frontiers of these six targets are **not reachable by the local rewrite class**, even though several are within 10–20% of it. Contributors running mechanical pass-based optimizers on these artifacts should expect yields below the step and should not spend hosted-preflight budget confirming that.
- The headroom that does exist sits one level up: block- and stage-level restructuring (the direction taken by the uncredited-but-locally-tested `mldsa-ntt64-norm` 10,248-gas candidates: SWAR gathering, stack-permutation scheduling, accumulator seeding) — a strictly harder equivalence problem where the open risk is the pinned checker's proof search, not the size of the cut.
- The certification method itself is the transferable result: a sound constant/symbolic interpreter with per-byte memory, run over a linear disassembly, turns "there is no easy fruit here" from an opinion into a deterministic, re-checkable number. Combined with the keccak24 floor proof (a *lower* bound on what any artifact can achieve), it brackets the frontier from both sides for the mechanical class.

## 5. Limitations

The bounds are upper bounds for the rewrite class of Section 1 only; they say nothing about structured redesigns, and they do not prove that no *other* local rule class exists. The abstract interpreter is the reference implementation of the rules as written; a transfer-function bug would invalidate a count (the counts were cross-checked against independent dynamic tallies: e.g. the `sphincs` duplicate-write census matches the `debug_traceCall` write histogram on the pinned witness). Failure-path gas and revert payloads are outside `evm-equivalence-v1` and outside these counts. No claim is made about the circuit-format targets beyond `keccak24`.

## 6. Reproduction

1. For each target, take the credited artifact from `research/artifacts/` (paths in Section 3) and linearly disassemble `bytecode` with the standard `PUSH1..PUSH32` length table.
2. Run the forward abstract interpretation with the transfer rules of Section 1 (constants, shared input symbols, per-byte memory with ⊤-collapse). Count windows where a rule rewrites the window strictly cheaper; sum the Prague static costs (`PUSH1..PUSH32` = 3, `DUPn`/`SWAPn` = 3, `MSTORE` = 3 + memory expansion, identities remove their own opcode = 3 + push delta).
3. Compare against the `min_step_delta` of each target as pinned in `baselines/<target>/` (and the live frontier, which may have moved since this note's date — the note's claims are dated to the frontier values quoted in Section 3).
