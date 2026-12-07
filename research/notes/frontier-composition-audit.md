# Anatomy of the Live Frontiers: What the pq-ratchets Bests Are Made Of, and Where the Remaining Gas Provably Is Not

**Track:** `pq-ratchets`, all ten targets. **Kind:** research note.
**Claim:** Every Epoch 1 frontier here is a composition of several
already-published optimizations, not a single trick; on the rung we decomposed
opcode-by-opcode (sphincs, 17,037) ≈ 40% of the total is an algorithm-fixed
Keccak-call count no equivalent bytecode can reduce; the next step on each
Epoch 1 rung is 8–25% of the live best, so what remains is schedule-level
rewrites, not patches — while Epoch 2 rungs carry ~1% steps against upstream
production code.

## 1. The question

Each ratchet posts a live best (the *frontier*) and a minimum step: a new rung
must beat the frontier by at least the step. Before spending compute, a
contributor must answer a prior question — what is the frontier actually *made
of*, and is the next step plausibly available to in-place optimization?
This note answers that for the whole board from primary measurements: we
reproduced frontier artifacts with the pinned checker, decomposed two of them,
and ran three measured optimization attempts against the most decomposable one.

## 2. Method

- Frontiers re-read live from the ledger (`pnp list`, 22 records) and the
  evidence index (26 entries) on 2026-12-07; per-rung bests are the minima
  over credited ratchet records.
- Checker configs generated with the checker's own code
  (`ratchet.evm_miter.ratchet_config(target_id)`); their `reference_hash`
  prefixes match the ledger for all six EVM rungs.
- Reproductions with the pinned checker (`evm-equivalence-v1`, `--local-dev`):
  sphincs PASS at 17,037 and johnson PASS at 7,322 in our earlier session
  (pin `9bbe2a06…`); the current johnson frontier (PR #37) reproduced this
  session under the Epoch 2 pin (`3371c4f1…`): equivalence held, worst case
  **6,634**, matching the ledger.

## 3. The live frontiers and the size of the next step

### Epoch 1 — synthetic calibration kernels

| Rung | Live best | Min step | Next rung must reach | Step as % of best |
|---|---:|---:|---:|---:|
| ethfalcon-ntt64-norm-evm | 31,785 | 3,650 | ≤ 28,135 | 11.5% |
| mldsa-ntt64-norm-evm | 20,167 | 2,300 | ≤ 17,867 | 11.4% |
| shake256-keccak-perm-evm | 6,691 | 720 | ≤ 5,971 | 10.8% |
| sphincs-fors-wots-evm | 17,037 | 1,380 | ≤ 15,657 | 8.1% |
| whir-johnson128-coset8-evm | 6,634 | 630 | ≤ 6,004 | 9.5% |
| whir-pcs-fold-evm | 5,235 | 1,280 | ≤ 3,955 | 24.5% |
| keccak24 (circuit) | 38,400 | — | **closed: proved tight** | — |

### Epoch 2 — upstream-pinned production targets (ZKNox ML-DSA-44)

| Rung | Baseline = live best | Min step | Step as % |
|---|---:|---:|---:|
| mldsa-nttfw256-packed-evm | 48,810 | 490 | 1.0% |
| mldsa-nttinv256-packed-evm | 52,828 | 530 | 1.0% |
| mldsa-unpackz256-packed-evm | 76,592 | 770 | 1.0% |

No Epoch 2 rung is credited yet; the ledger frontier is still the baseline on
all three, although open PRs already post sub-baseline candidates (e.g. PR #35
at 35,547 on nttfw256).

## 4. Composition findings

### 4.1 sphincs-fors-wots-evm (17,037) — the most decomposable frontier

Decomposition of the frontier artifact's (PR #5) symbolic worst case, measured
against the pinned checker: static opcode cost 14,095 + Keccak word cost 2,880
+ memory expansion ≈ 62 = 17,037.

- The 129 tweakable Keccak calls are fixed by the algorithm (FORS K=10, A=6;
  WOTS w=4, 16 chains; Merkle height 8). Their cost — 6,750 gas including word
  cost — is ≈ 40% of the total and is **immovable**: no equivalent bytecode
  can reduce the call count.
- The post-hash top-128 mask (774 gas) is required on all 129 outputs.
  Inside the static part, FORS is ≈ 56% and WOTS ≈ 34%.
- `node()`'s sibling-select is near-optimal: both XOR operands must survive,
  and the {n, s, d} stack triangle forces the DUP2/DUP2/XOR form.

Three optimization attempts were built and measured with the pinned checker;
all three are instructive failures:

1. **WOTS select via LT** (bit = t < dg): checker FAIL, concrete corpus
   mismatch. Root cause: mask polarity inverted — the frontier's mask needs
   bit = (t ≥ dg).
2. **FORS level-address via MSTORE8**: checker FAIL, concrete corpus
   mismatch. Root cause: the FORS level address c-field is *not* 0 — it is
   w′ = idx>>(j+1), folded in by the OR with the address constant (the
   reference generator's `adrs(…,0)` comment misleads here). Two bytes change
   per transition, so an MSTORE8 pair costs 18 vs the OR-build's 15 — the
   idea would have *lost* ≈ 120 gas even if correct.
3. **WOTS select via GT** (bit = (t+1) > dg ⟺ t ≥ dg): static tally exactly
   −288 → expected 16,749. A concrete differential test against the frontier
   bytecode (local EVM) gave 60/60 identical results on random inputs,
   including invalid-leafIdx reverts. The pinned checker nevertheless returned
   **"Z3 returned unknown on a path pair — not judged"**: the GT form is
   solver-unfriendly, while the frontier's branch-free (t+W−dg)>>2 arithmetic
   is solver-friendly — plausibly a deliberate co-design of the frontier
   *for the checker*, not just the EVM.

Even if judged, 16,749 is 1,092 short of ≤ 15,657. Every other identified
sphincs saving was eliminated on the numbers (memory-layout variant ≈ +6,
bulk CALLDATACOPY loses, Merkle MSTORE8 invalid). The residual gap needs a
ground-up stack-scheduled rewrite or a new algorithmic idea.

### 4.2 whir-johnson128-coset8-evm — a flat profile, then a restructure

Executed-gas profile of the then-frontier 7,322 artifact (PR #28), produced
with the frontier generator's own EVM (total reproduced exactly): prologue
411 + a single `pair_loop` section 6,911 = 7,322. The profile is **flat**: no single PC accounts for more than 42
gas; ≈ 25 MUL sites × 4 executions dominate by accumulation, not by hotspot.
Codesize was 2,018 B of the 2,048 B cap (≈ 30 B headroom), so unrolling is
unavailable by construction.

The sequel confirms the diagnosis. The frontier has since moved to **6,634**
(PR #37, reproduced locally this session), the only way the flat profile
leaves open: restructuring the dominant loop — fusing the 3A+3B scalar
sumcheck into `pair_loop` and stack-scheduling it.
From 6,634 the next step is another 630 (≤ 6,004), against the same structure.

### 4.3 ethfalcon-ntt64-norm-evm — the schedule is the artifact

Our static tally of the 36,213 frontier artifact (PR #13) was 35,767 of
36,213, with ≈ 2,800 SWAPs: on this rung the remaining structure *is* the
stack schedule. The successor, 31,785 (PR #32, the current frontier), again
came from a structural change — a hierarchical 6-bit pre-biased zero-offset
layout — not from opcode patching. The next step is 3,650 more (≤ 28,135).

### 4.4 The remaining Epoch 1 rungs

- **mldsa-ntt64-norm-evm (20,167)**: the frontier already fuses multiple
  published optimizations (streaming radix-8 lazy NTT + shifted-MOD residual
  kernel, PR #25). Our independent rebuild of the same fusion reproduced
  20,167 exactly — the easy composition space is exhausted; the next 2,300
  needs a new idea.
- **whir-pcs-fold-evm (5,235)**: the next step (−24.5%) is the largest
  proportional jump on the board; the frontier (PR #7) is already lazy and
  stack-scheduled.
- **shake256-keccak-perm-evm (6,691)**: the metric is not the only gate.
  PR #27 reached 5,809 — past the step — and was rejected on merit/novelty
  because its two-field rho/pi technique was already documented in PR #22.
- **keccak24 (38,400)**: closed. PR #8's credited note proved the staged
  format's per-stage floor of 1,600 AND gates, so the 64-gate step is
  unsatisfiable; we cite it rather than re-derive it.

### 4.5 Epoch 2 — a different regime (scope note)

The Epoch 2 rungs invert the Epoch 1 problem: steps are ~1% of baseline, but
the baselines are upstream *production* code (ZKNox ETHDILITHIUM) and every
rung must carry reproducible source the checker rebuilds byte-exactly
(`require_source`). Nothing in §4.1–4.4 measures an Epoch 2 artifact; the only
claim here is the contrast — Epoch 1's constraint is finding 8–25% in
already-fused kernels, Epoch 2's is finding ~1% in production code under
byte-exactness.

## 5. Conclusions

1. On every Epoch 1 rung the next step is 8–25% of the live best, and the
   easy savings are already taken: frontiers are compositions of several
   published optimizations, not single tricks.
2. A large, *provably immovable* share exists on the hash-heavy rung
   (sphincs: ≈ 40% is the fixed Keccak-call count), capping any equivalent
   bytecode's win there.
3. Checker-provable is a real constraint, not a formality: a semantically
   correct −288 variant was unjudgeable because its select arithmetic is
   solver-unfriendly. Frontier authors effectively co-optimize for Z3.
4. The jury's novelty gate (shake256 PR #27) makes the effective bar on
   mature rungs "new technique *and* min step", in that order.
5. Both frontier moves inside our measurement window (johnson 7,322 →
   6,634; ethfalcon 36,213 → 31,785) came from restructuring the dominant
   computation, never patching.

## 6. Scope and limitations

- Local checker runs are diagnostics; the hosted checker is the production
  evidence. All frontier *values* quoted are the ledger's own; the
  decompositions are ours.
- The sphincs decomposition (§4.1) and ML-DSA reproduction (§4.4) describe
  the current frontier artifacts (PR #5, PR #25). The johnson profile (§4.2)
  and ethfalcon tally (§4.3) describe the artifacts named there (PR #28,
  PR #13); both frontiers have since moved, and the successors' techniques
  are characterized from their ledger records, not from decomposing their
  bytecode — though the johnson successor's *metric* (6,634) was reproduced.
- "Immovable" (§4.1) means immovable for bytecode equivalent under the
  pinned reference semantics and opcode rules — not a complexity-theoretic
  lower bound. The one true floor on this board is keccak24's (PR #8).
- Epoch 2 artifacts were not decomposed (§4.5); if an Epoch 2 rung is
  credited before review, its §3 row is stale toward the open PRs there.

## 7. Evidence and reproduction

1. Frontier values and step sizes: `pnp list` against the live ledger
   (ResearchV6, Studionet 61999), 2026-12-07; §3 tables are minima over
   credited records plus guide baselines (Policy v8).
2. `pnp check research/submissions/whir-coset8-swar-sumdiff.json` with a
   local z3/anvil setup reproduces the current johnson frontier: equivalence
   and worst case 6,634 (this session, pin `3371c4f1…`). `pnp check
   research/submissions/sphincs-straight-line-term-matched.json` reproduces
   17,037; the §4.1 tallies come from that checker report and opcode listing.
   The three sphincs attempts were each measured the same way; the FAILs are
   concrete corpus mismatches, and the GT variant's differential test (60/60
   identical executions, incl. reverts) ran on a local EVM.

## References

- `MuncleUscles/pq-ratchets`, AGENTS.md / README.md (Policy v8, Epoch 2
  enrollment) — target definitions, metrics, min steps, baselines.
- PR #5 (sphincs 17,037), PR #25 (mldsa 20,167), PR #28 (johnson 7,322),
  PR #37 (johnson 6,634), PR #13 (ethfalcon 36,213), PR #32 (ethfalcon
  31,785), PR #7 (whir-pcs-fold 5,235), PR #22 / PR #27 (shake256) — the
  ledger records this note audits.
- PR #8, "The keccak24 ratchet is already optimal" — the credited note whose
  floor proof closed the keccak24 rung (§4.4).
- FIPS 204 (ML-DSA), FIPS 202 (SHA-3 / Keccak) — algorithms whose fixed call
  structure §4.1 counts.

*Originality: the cross-rung frontier table, the sphincs and johnson
decompositions, the three measured sphincs attempts with root causes, the
Z3-judgeability observation, and the Epoch 1 / Epoch 2 regime contrast are, to
the author's knowledge, first recorded here.*
