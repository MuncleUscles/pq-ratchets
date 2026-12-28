# The `leanpcs-gf128-mulfield-coset8-evm` reference folds a coset upstream never folds, and its `ok` flag is forgeable after the fact

**Track:** `pq-ratchets`, target `leanpcs-gf128-mulfield-coset8-evm` (Epoch 3C, Policy v8;
`reference_hash` `cdc17dfc…7807`; `Reference.sol` SHA-256 `827f1b21…ede`).

**Kind:** research note — upstream-discrepancy audit with a reproducible counterexample.

**Claim in one line.** The target is pinned in `target.json` to leanEthereum/leanPCS@`38432076`
`eip-draft-mulfield.md` · `mulfield + foldCoset8 (GF(2^128) k=3 WHIR coset fold)`, the README
calls it "Full production size" and says the fold matches leanVM `whir.rs::fold_row`. The pinned
draft contains no `foldCoset8`, no WHIR fold, and no sumcheck — it specifies only the `MULFIELD`
opcode — and leanVM's `fold_row` never folds 8 lanes in 3 rounds: `derive_config` folds 64 lanes
in 6 rounds at level 0 and 16 lanes in 4 rounds at every later level, with combiner
`alpha + beta·x` and a transcript-bound claim update. The enrolled kernel instead folds 8 lanes
with bare challenges and returns `ok = (XOR_i coset[i] == sumcheckClaim)`, a check that occurs
nowhere upstream and that any caller satisfies after the fact by setting the claim to the XOR —
`ok` does not even depend on the challenges. The GF(2^128) multiplication itself is correct
(it passes all of the draft's test vectors); everything wrapped around it is repo-authored.

## 1. Discrepancy table (every row read from source at the pinned commits)

Pins: leanPCS@`38432076ad4b8154f427f4e0eb851e8f799d8dc3` `eip-draft-mulfield.md`;
leanVM@`b813e6792f81be77b6b6bef8baae539a0426fe48` `crates/verifier/src/{whir.rs,field.rs}`
(the leanVM commit this track already pins for `leansphincs-144bit-wotsc-leaf-evm`);
enrolled `baselines/leanpcs-gf128-mulfield-coset8-evm/{Reference.sol,target.json}`.

| quantity | pinned upstream | enrolled `Reference.sol` |
|---|---|---|
| named function | draft defines `MULFIELD` (0x1f) only; `foldCoset8`, `sumcheck`, `coset` occur 0 times | invented `foldCoset8(uint256[8],uint256[3],uint256)` |
| field | E = K[X]/(X²+YX+1), K = GF(2)[Y]/(Y⁶⁴+Y⁴+Y³+Y+1) (draft and leanVM `field.rs` agree) | same tower, same encoding `a0 \| a1<<64` (this row matches) |
| fold width / rounds | `INITIAL_FOLDING_FACTOR = 6` (64 lanes), `SUBSEQUENT_FOLDING_FACTOR = 4` (16 lanes), residual ≤ 2⁵ sent in clear; `derive_config` yields folds ∈ {6, 4} only | k = 3: 8 lanes, 3 rounds — a shape `derive_config` cannot produce at any `log_n` |
| pair-folds per row | 63 (level 0), 15 (later levels) | 7 |
| combiner | `values[i] = values[2i+1] + (alpha + beta·x)·values[2i]`, x the row's domain point in K, (alpha, beta) sampled per round after grinding | `e1 ^ mulfield(challenge_r, e0)`: no beta, no domain point x |
| claim / consistency | per round the transcript supplies 4 sumcheck scalars (u0, w, c0, c1) and `claim = u0 + beta·c0 + alpha·(u0 + claim + alpha·w + beta·(c0 + c1))`; queries and OOD claims are glued into the running claim | `ok = (XOR_i coset[i] == sumcheckClaim)`, returned, never reverted; no transcript, no scalars, no gluing |
| top-128 bits | `MULFIELD` **ignores** them (draft §Specification step 3, with a test vector: `3·5 = 15` under garbage top halves); canonicality is the caller's duty | reverts on any nonzero top-128 bit in coset, challenges, or claim |

So the kernel is not upstream's fold at any parameter set: it is a repo-authored 8-lane fold
wearing the draft's field and leanVM's pairing order. The `target.json` `upstream.function`
string, "Full production size", and "matching `whir.rs::fold_row`" labels are unsound for it.
(Epoch 1 targets are honestly labelled synthetic; this Epoch 3 target is not.)

## 2. Counterexample: `ok = 1` is free, and two cosets collide exactly

`ok` is a function of `(coset, sumcheckClaim)` alone. For **every** coset and **every**
challenge triple, setting `sumcheckClaim := XOR_i coset[i]` after seeing the coset gives
`ok = 1`; varying the challenges cannot change `ok`. Upstream, the claim is the one quantity
the prover may not choose post hoc: it is carried through the transcript and updated by the
sumcheck scalars before (alpha, beta) are sampled. A consumer reading `ok = 1` as "sumcheck
consistent", as the README's "sumcheck consistency flag" invites, is reading a flag the caller
sets for free.

Concretely, with challenges `(0, 0, 0)` the fold returns `coset[7]`, so

```
coset = [1, 1, 0, 0, 0, 0, 0, 0],  challenges = [0, 0, 0],  sumcheckClaim = 0
    -> folded = 0, ok = 1
```

byte-identical output to the all-zero coset, although the two rows differ and neither was
checked against any commitment, query position, or domain point. This is not a linearity
triviality of folding in general: upstream `fold_row`'s output is compared against the glued
claim at a sampled query, so a substituted row must still fold to a value fixed before the
challenges existed. Here nothing is fixed before anything: coset, challenges, and claim are
all free inputs, and the only consistency equation among them is satisfiable by construction.

## 3. What does match, stated plainly

The multiplication is upstream's. Transcribing `Reference.sol`'s `clmul64`/`reduce128`/
`mulfield` and running the draft's seven test vectors (zero, identity, Y⁶³·Y, X·X, X·(YX+1),
general product, inverse) reproduces every expected value, and the pairing
`e1 + c·e0` is `fold_row`'s pairing with the combiner specialised to `beta = 0`. The
discrepancy is therefore not "wrong field arithmetic" — it is that a correct `mulfield` has
been enrolled inside an invented k = 3 fold with an invented claim check, and labelled as the
production upstream fold. Gas records on this target (baseline 161,193; frontier 11,740 at
PR #244) measure 7 multiplications of a shape upstream never executes, not the 63/15
pair-folds of a production row; they do not transfer to a leanVM/leanPCS verifier as-is.

## 4. Consequence for the track

- The `exec_gas` frontier remains valid as equivalence to *this* reference; no rung's proof
  is impugned, and the mulfield optimisation work is real.
- But its stated provenance ("upstream `foldCoset8`", "full production size", "matching
  `fold_row`", "sumcheck consistency flag") is incorrect, and `ok` must not be consumed as a
  sumcheck check by anyone wiring this kernel into a verifier.
- Fixing provenance requires a target change, not a rung: either relabel the kernel as a
  synthetic Epoch-1-style mulfield benchmark (dropping the upstream function, production-size,
  and sumcheck claims), or re-pin to a real upstream shape — a 64-lane level-0 row fold
  (6 rounds, combiner `alpha + beta·x`, claim update with its 4 scalars) or the draft's bare
  `MULFIELD` semantics including ignored top-128 bits. Merely widening the ABI to 64 lanes
  would still leave the claim equation invented.

## 5. Reproduce

`reproduce.py` (stdlib only, run it as-is) checks: (1) the pinned claims in `target.json`;
(2) the reference `mulfield` transcription against all seven draft test vectors — all pass;
(3) `derive_config` fold counts for `log_n = 6..39` are exactly {6, 4}, so k = 3 never
occurs; (4) the §2 collision `(0, ok=1)` for both cosets, and 200 random cosets where
`claim := XOR(coset)` yields `ok = 1` under two independent random challenge triples each.
Source readings: grep the pinned draft for `foldCoset8|sumcheck|coset` (0 hits) and
read its Specification step 3 (top-128 ignored); read `whir.rs` constants
`INITIAL_FOLDING_FACTOR`/`SUBSEQUENT_FOLDING_FACTOR`/`RESIDUAL_MAX_LOG`, `derive_config`,
`fold_row`, and the claim update in `verify_whir`.

## 6. Limitations

- Provenance/semantics only: **not** a break of leanPCS, leanVM, or WHIR, and not a claim
  that the fold arithmetic is wrong — §3 verifies it against upstream's own vectors.
- "Forgeable" means `ok` is satisfiable post hoc inside this kernel's ABI; it does not
  exhibit a forgery against a deployed verifier, which binds rows to commitments and
  transcript challenges this kernel omits.
- Counterexample values come from transcribing `Reference.sol` (74 lines, read in full),
  not replaying the reference bytecode; equivalence-proved frontier artifacts inherit the
  reference semantics, so the conclusion carries to them.
- leanVM is read at `b813e679`, the commit this track pins elsewhere; the enrolled target
  pins no leanVM commit for its `fold_row` claim, which is part of the discrepancy.
  Later upstream commits may change fold geometry; the draft pin `38432076` is exact.
