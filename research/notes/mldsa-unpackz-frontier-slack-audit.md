# The `mldsa-unpackz256-packed-evm` frontier has no local slack: every >=2 op/pair saving is proof-blocked

**Track:** `pq-ratchets`, target `mldsa-unpackz256-packed-evm` (Epoch 2).
Credited frontier 23,296 exec_gas (PR #224); rung threshold <=22,526
(min step 770). Frontier artifact re-verified with the official local
checker: equivalence holds, 23,296 exec_gas.

**Kind:** research note — a frontier slack audit with impossibility
proofs for the natural saving directions.

## Claim

The credited frontier artifact has no local slack within its
construction family: every saving of >=2 ops/pair (>=768 gas over
128 pairs, i.e. enough to clear the 770-gas min step) is blocked by
a proof, not merely un-found. A future rung needs a new construction,
not micro-optimization of this artifact.

## Construction recap

128 pairs x 8 coefficients. Per pair ~171 gas: gather+spread 67 (two
MULMOD spreads modulo 2^234-1 / shifted, multiplier copies at spacing
78, the fold copy supplies the f0/f4 field), delta byte-swap 32,
canonical residue 27 (borrow-fold subtracts 8,191 = 2^23-q when
f>131,072), staggered overlapping stores 24, norm check 21 (trick:
((f+78) mod 2^18) >= 157 iff 79<=f<=262,065). Static sum 22,401 +
memory expansion 900 = 23,296.

## Impossibility results (basis-bit argument)

For a spread (x*M) mod N masked by D to equal a bit-permutation P(x)
for all x in the window domain, basis inputs x=2^a force: every set
bit q of M must satisfy, for all a, if q+a lands in the selected
support S then P(2^a)=q+a. Computing the allowed set:

1. **Plain MUL cannot replace either MULMOD.** Allowed multiplier
   bits are exactly the frontier bits {25,103,181} (lo) /
   {62,140,218} (hi) plus overflow bits; the fold field (f0/f4, 18
   selected positions) is uncovered without modular wrap.
   Brute-force over slot permutations and window shifts in [-5,11]
   also finds no pollution-free plain-MUL multiplier.
2. **One MULMOD cannot spread 8 coefficients.** With x the full
   144-bit window and modulus 2^256-1, the allowed multiplier bit
   set is empty for the frontier slot order and for 20,000 random
   slot permutations.
3. **Component optimality (simulation-verified):** D masks essential
   (garbage pollutes fields); delta swap is the optimal outer-byte
   swap; norm needs the two-sided compare (one-bound variants fail
   at f=78/79 and f=262,065/262,066); both store masks essential;
   acc AND cannot be deferred; 4- or 16-coefficient regrouping is
   equal or worse per coefficient; byte-unrotation cannot come from
   spread shifts (calldata byte order is descending).

## Implication

The 770-gas min step (3.3%) cannot be cleared by tuning this
artifact. Candidate directions for a genuinely new construction: a
different modulus/window geometry where the fold field is not needed,
or a layout where canonical+norm share work across pairs. Until then,
effort is better spent on targets whose frontier is younger (e.g.
keccak-f1600-24r, 1.8% step) — consistent with the frontier-window
audit in PR #346.
