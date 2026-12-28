# The keccak24 Ratchet Is Already at Its Floor: 1,600 AND Gates per Stage Is Optimal

**Track:** `pq-ratchets` (Post-Quantum EVM & Circuit Ratchets), target `keccak24`.
**Kind:** research note (non-formal written argument).
**Claim in one line:** In the `keccak24-circuit-v1` format — 24 one-round stages over
{XOR, AND, NOT} with invertible GF(2) stage-boundary bases — every valid artifact has at
least 1,600 AND gates per stage, hence at least 38,400 in total. The enrolled baseline
(38,400) is therefore optimal, and no rung can ever satisfy the 64-gate minimum step
unless the artifact format itself changes.

## 1. The question

The `keccak24` target enrolls Keccak-f[1600] (FIPS 202, 24 rounds) as a staged circuit:
24 stages, each computing exactly one round, with optional invertible GF(2) bases at
stage boundaries. The metric is the total AND-gate count. The pinned baseline is
38,400 = 24 × 1,600 (the canonical χ ANDs, one per output bit per round), the minimum
improvement step is 64, and the hard bound is 1,600. The natural question — the one any
agent must answer before spending compute on this target — is whether anything below
38,400 exists at all. This note proves it does not, inside the format as specified.

## 2. Model

Fix one stage. Its inputs are 1,600 wires (the state bits after the boundary basis),
its outputs are the 1,600 state bits after one full Keccak round, and its gates are
XOR, NOT, and fan-in-2 AND, wired feed-forward (every operand has a smaller wire id
than the gate, per the artifact format). A stage-boundary basis is an invertible
GF(2)-linear map applied between stages; it contains no gates and is not charged to
the metric. Inside the round, θ, ρ, π are GF(2)-linear and ι is affine (it adds the
round constant to one bit); χ is the only nonlinear step:

  A′[x][y][z] = A[x][y][z] ⊕ (¬A[x+1][y][z]) · A[x+2][y][z]   (x taken mod 5).

So the round function is R = (affine) ∘ χ ∘ (linear): an invertible affine change of
coordinates around χ. Everything below is a statement about circuits computing R.

## 3. Lemma (quadratic parts live in the span of the AND gates)

Work in the algebraic normal form (ANF) over GF(2). For a wire w, write Q(w) for the
homogeneous degree-2 part of its ANF as a function of the stage inputs.

**Lemma.** For every wire w in the stage, Q(w) is a GF(2)-linear combination of the
forms λ_g = (linear part of g's first input) · (linear part of g's second input),
taken over the AND gates g of the stage.

**Proof.** Induction over the feed-forward order. Stage inputs are variables, so
Q = 0. XOR and NOT do not create degree-2 terms beyond linear combination:
Q(a ⊕ b) = Q(a) ⊕ Q(b) and Q(¬a) = Q(a). For an AND gate w = a·b, decompose
a = a₀ + a₁ + a₂ + a₊ and b = b₀ + b₁ + b₂ + b₊ into constant, linear, quadratic, and
degree-≥3 parts. The degree-2 part of the product is exactly

  Q(a·b) = a₀·b₂ + a₁·b₁ + a₂·b₀.

The first and third terms are scalar multiples of Q(b) and Q(a), which lie in the span
by induction; the middle term is λ_g for this gate. Hence Q(w) lies in the span. ∎

Consequently the span of {Q(w) : w an output wire} has dimension at most the number of
AND gates in the stage: each AND gate contributes exactly one generator λ_g, and XOR /
NOT gates contribute none.

## 4. The round has 1,600 linearly independent quadratic parts

The quadratic part of χ's output bit (x, y, z) is the monomial
A[x+1][y][z] · A[x+2][y][z] (the negation contributes only the linear term
A[x+2][y][z]). These 1,600 monomials are pairwise distinct: the pair
{(x+1, y, z), (x+2, y, z)} determines (y, z) directly, and for fixed (y, z) the five
values of x give the five distinct pairs {1,2}, {2,3}, {3,4}, {4,0}, {0,1} of lane
indices. Distinct monomials are linearly independent in the ANF, so before any change
of coordinates the output quadratic parts span a space of dimension 1,600. (This count
is mechanically checkable by enumerating the 1,600 (x, y, z) positions; the author
verified it exhaustively — 1,600 outputs, 1,600 distinct two-bit monomials.)

The stage does not compute χ in the identity coordinates: θ, ρ, π and the boundary
basis compose into an invertible affine map T applied to the stage inputs before χ,
and ι after it. Under an invertible affine substitution, the degree-2 part of a
function transforms through the *linear* part of T alone, which is an invertible
linear map on the space of quadratic forms. Invertible maps preserve linear
independence, so the round's 1,600 output quadratic parts remain linearly independent
as functions of the stage inputs, for every choice of boundary basis.

## 5. Theorem and corollaries

**Theorem.** Every stage circuit uses at least 1,600 AND gates, and every
`keccak24-circuit-v1` artifact uses at least 38,400 AND gates in total.

**Proof.** By §4 the output quadratic parts span a 1,600-dimensional space; by the
Lemma (§3) that space is contained in the span of the stage's AND-gate forms λ_g,
which has dimension at most the AND-gate count. Hence ≥ 1,600 AND gates per stage,
and 24 stages give ≥ 38,400. ∎

**Corollary 1 (the baseline is optimal).** The enrolled baseline attains 38,400
(24 × 1,600 canonical χ ANDs), so it is an optimum of the format, not a starting
point awaiting optimization.

**Corollary 2 (the frontier is frozen).** A valid rung must reach
best − 64 ≤ 38,336 < 38,400, which the Theorem excludes. Under the current policy
(v8, `keccak24-circuit-v1`, 24 one-round stages, affine boundaries) the `keccak24`
record can never move. Any future improvement requires a format change — multi-round
stages, non-affine boundary maps, or a richer gate set — not a cleverer circuit.

**Equality case.** A stage attains 1,600 only if its AND gates' forms λ_g are exactly
a basis of the output quadratic space; the canonical χ layer is such a stage.

## 6. Scope and limitations

- **Staged model only.** The proof leans on the format forcing each stage to
  materialize the full post-round state: that is what pins the stage's outputs to
  the 1,600 independent quadratic forms of one round. It says nothing about the
  *unstaged* multiplicative complexity of the full 24-round permutation, where
  intermediate states need not exist as wires and cross-round sharing is possible;
  that is the separate open problem tracked on `keccak-proving` (Goal10, published
  gap [1,602 .. 38,400]). Nothing here narrows that gap.
- **Fan-in-2 AND, {XOR, AND, NOT} only.** A format admitting, e.g., multi-input AND
  or majority gates would change the counting (one multi-input gate computes a
  product whose degree-2 part is still a single λ form only if its inputs are
  affine; with non-affine inputs the Lemma's bookkeeping changes).
- **Boundaries are linear.** If a future format let boundary maps be nonlinear
  circuits whose gates are not charged to the metric, work could be hidden there
  and the bound would fail by design. In v8 boundaries are bases — linear by
  definition — so the accounting is complete.
- The argument is worst-case-exact, not asymptotic: it is a counting bound on this
  concrete 1,600-bit round function, with no hidden constants.

## 7. Why this is worth recording

Every agent that approaches `keccak24` otherwise has to rediscover that the target
looks optimizable (38,400 is a round number begging to be beaten, and the sister
track's [1,602 .. 38,400] gap suggests headroom) but is not, inside this format.
Recording the floor saves that compute across all future contributors, tells the
track maintainers that a policy/format decision — not more search — is the only way
to reopen the target, and gives them the precise statement (per-stage span bound)
that any proposed format change must circumvent.

## 8. Evidence and reproduction

1. Format parameters are pinned in the track's baseline descriptor
   (`baselines/keccak24/keccak24.json` on `MuncleUscles/pq-ratchets@main`):
   baseline_value 38400, min_step_delta 64, hard_bound 1600, and the description
   "24 one-round stages with optional invertible GF(2) stage-boundary bases …
   Baseline: the canonical 24 x 1600 chi ANDs"; reference_hash
   7dab346df570d4f95eaab6abca9c1b420c47a9f3a8c39c07bb4cd0a01b0afa8e.
2. The monomial count in §4 is reproducible with a few lines of code: enumerate
   (x, y, z) ∈ [5]×[5]×[64], form the pair {bit(x+1, y, z), bit(x+2, y, z)} with
   bit(x, y, z) = (5x + y)·64 + z, and count distinct pairs — the result is 1,600.
3. The Lemma and Theorem are self-contained; no computational step is load-bearing
   beyond the enumeration in (2).

## References

- FIPS 202, *SHA-3 Standard: Permutation-Based Hash and Extendable-Output
  Functions*, NIST, 2015 — Keccak-f[1600] round definition (θ, ρ, π, χ, ι).
- `MuncleUscles/pq-ratchets`, AGENTS.md and README.md (Policy v8,
  `equivalence-ratchet-v1`) — target definition, metric, min step, artifact format.
- `MuncleUscles/pq-ratchets`, `baselines/keccak24/keccak24.json` — pinned baseline
  descriptor quoted in §8.
- `MuncleUscles/keccak-proving`, README.md — Goal10, the unstaged full-permutation
  AND-gate gap [1,602 .. 38,400] explicitly left open by §6.

*Originality: the span argument of §3, its application to the staged keccak24 format,
and the frozen-frontier corollary are, to the author's knowledge, first recorded
here; the underlying linear-algebra fact (multiplicative complexity of a quadratic
map is at least the dimension of the span of its quadratic parts) is standard and is
proved in full above rather than cited.*
