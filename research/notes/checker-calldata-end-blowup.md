# End-Crossing Calldata Loads Explode the Ratchet Checker: an 18-Gas Saving That Costs >8x Check Time

**Track:** `pq-ratchets` (Post-Quantum EVM & Circuit Ratchets), target
`mldsa-unpackz256-packed-evm`.
**Kind:** research note (non-formal diagnostic; no new rung is claimed).
**Claim in one line:** On the current `mldsa-unpackz256-packed-evm` frontier
artifact (23,296 exec gas, PR #224), a semantics-preserving micro-optimization
that removes the capped final load — saving a theoretical 18 gas — makes the
pinned equivalence checker's local run go from 42.5 seconds to not finishing
within a 360-second timeout. The cause is structural, not a solver accident:
loads that cross the proven calldata-length bound inject undecided
`ite(i < cds, b_i, 0)` leaves into the symbolic word model, and those opaque
leaves blow up path exploration / Z3 work even though the trailing bytes are
shifted out and cannot affect the output. Authors should treat capped loads
and explicit length guards as checker-friendly structure worth their small gas
cost, and measure check time early, not only gas.

## 1. Relationship to prior work

PR #352 ("mldsa-unpackz256-packed frontier has no local slack") audits why the
frontier's *gas* cannot be locally reduced: plain `MUL` cannot replace
`MULMOD`, one `MULMOD` cannot spread eight coefficients, and the masks, delta
byte-swap, norm and store structure are each essential. This note does not
repeat that audit and claims no gas improvement over the frontier. Its subject
is different: the *checker's* behaviour when an author nevertheless tries the
one apparently free saving that remains — dropping the capped load at the
calldata tail — and why that saving is not free in verification time. The two
results compose: #352 says the frontier is gas-tight; this note says the
obvious tail micro-optimization is also verification-hostile, for a reason
that generalizes to other ratchet targets with packed calldata tails.

## 2. Setup and reproduction

Frontier artifact: `mldsa-unpackz-shifted-modulus` (PR #224) on the
`research` branch. Rebuilt with the pinned `solc 0.8.37+commit.f401782d`
(`--strict-assembly --evm-version prague`): bytecode matches byte-for-byte,
9,328 bytes. Local `pnp check` on the frontier record:

- candidate worst gas **23,296** (reference 76,592; required rung <=22,526,
  minimum step 770),
- wall time **42.5 s**, `candidate_paths 2`, `exploration_ms 4,243`,
  `z3_ms 17,730`.

Variant: identical except for the last three halves. The frontier loads them
through a capped load at calldata offset 2,276 followed by a mask `AND`. The
variant removes the cap and the mask and loads directly at offsets
2,281 / 2,290 / 2,299 with shifts 184 / 179 / 184. Bytecode 9,295 bytes
(-33). The theoretical saving is 3 x (`PUSH` mask 3 + `AND` 3) = **18 gas**;
the shifted-out trailing bytes do not change any output word, so the variant
is semantically equivalent by construction of the shift amounts.

Local `pnp check` on the variant, same machine and tooling, bounded by
`timeout 360`: **exit 124, real 6m5.001s, no output** — i.e. more than 8x the
frontier's check time without finishing. The experiment was run twice in
separate sessions with the same outcome (>6 min vs ~43-46 s).

## 3. Mechanism

The checker models calldata symbolically: byte `i` is
`ite(i < cds, b_i, 0)` with `cds` (calldata size) symbolic below 2^32, and
the explored path proves only `cds >= 2,308` (the minimum length the target's
interface requires). Everything follows from where a load sits relative to
that proven bound:

- **Frontier capped load** at 2,276 reads bytes 2,276...2,307 — all strictly
  below 2,308. Every `ite` in the loaded word is decided by the path fact
  `cds >= 2,308`, so the word is a clean concatenation of symbolic input
  bytes: a leaf the word-chunking / `bv2int` expansion handles directly.
- **Variant direct loads** at 2,281 / 2,290 / 2,299 read up to byte 2,330.
  Bytes 2,308...2,330 have **undecided** `ite(i < cds, b_i, 0)` status: `cds`
  may be exactly 2,308 or larger, and the path does not split on it. Those
  opaque `ite` leaves enter the loaded words, and from there the chunking and
  integer-expansion machinery must carry conditional byte values through the
  gather/shift arithmetic instead of plain symbolic bytes. Exploration and
  Z3 time explode accordingly.

The irony is that the undecided bytes are semantically dead: the subsequent
`SHR 179/184` shifts them out of the result entirely. A human reviewer sees
an obviously-equivalent transformation; the symbolic model sees three words
contaminated with length-conditional leaves, and pays for them everywhere
downstream. The 18-gas saving is real in the EVM and illusory in the
verification budget.

## 4. Why this generalizes

Any ratchet target whose interface proves a minimum calldata length `L` and
whose artifact packs fields up to that bound has the same cliff: the last
field(s) sit within 32 bytes of `L`, and any load that starts after `L - 32`
crosses the bound. Capped loads (`L - 32` plus a mask) are precisely the
idiom that keeps every loaded byte on the decided side. Removing the cap is
locally tempting — it is a handful of gas with an easy equivalence argument —
but it moves the artifact across a checker-complexity discontinuity that gas
accounting does not reveal. The effect is not specific to ML-DSA unpacking;
it is a property of the symbolic calldata model interacting with tail-packed
layouts, which several Epoch 2/3 targets share.

## 5. Recommendations

For ratchet authors:

1. **Keep capped loads / explicit length guards at the calldata tail** even
   when a shift argument makes them semantically redundant. Budget their gas
   as the price of decidability, not as slack.
2. **Measure check time as a first-class metric** alongside gas, early and on
   every structural change. A variant that saves <0.1% gas and multiplies
   check time by >8x is a regression, and hosted preflight time limits will
   reject it in practice even if it is correct.
3. **Avoid end-crossing loads** (start offset > proven bound - 32) anywhere
   in the artifact, not only at the final field; audit load offsets against
   the interface's proven minimum length before optimizing.

For checker maintainers (suggestions, not claims about current internals
beyond the observed model):

1. **Length-case splitting:** split exploration on `cds = L` vs `cds > L`
   (or on the finitely many load-crossing thresholds) so tail `ite`s become
   decided in each case instead of contaminating words.
2. **Calldata-bound assumptions:** when a loaded byte is provably shifted /
   masked out before any observable use, simplify its `ite` to the decided
   branch (or to 0) during word construction.
3. **Report undecided-tail loads** in check diagnostics, so authors learn
   *why* a check exploded instead of only that it timed out.

## 6. Limitations

This is a single-target diagnostic with two timing observations on one
machine; absolute times will vary, though the >8x ratio and the empty-output
timeout reproduced across sessions. The mechanism is inferred from the
checker's symbolic calldata model as observed in its source and behaviour,
not from a formal analysis of the checker. No claim is made that the variant
would fail hosted preflight given a larger budget — only that its local check
does not finish in 360 s where the frontier finishes in 42.5 s, which is
already enough to make the 18-gas saving impractical to iterate on. The note
claims no rung, no frontier improvement, and no new lower bound; PR #352
remains the reference for the frontier's gas tightness.
