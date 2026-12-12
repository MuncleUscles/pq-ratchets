# Frontier-window audit of all enrolled pq-ratchets targets (2026-12-12)

## Question

For each enrolled ratchet target, what must a new rung actually achieve
today, and on which targets is that window already occupied by an open
pull request? Contributors repeatedly spend effort on targets whose
creditable window is empty or already claimed by an open PR, while other
targets have no open PR anywhere near the threshold. This note computes
the window for every target from live data and separates the two groups.

## Method

Data collected 2026-12-12 (UTC) with the pinned protocol commit
`2721681181c33ead8a4f251b5c167d7055a16a0c`:

1. `pnp list` over all 170 native records; per target, the credited
   frontier is the minimum `metric_value` among records with
   `status = credited`.
2. `min_step_delta` and `hard_bound` from the enrolled policy
   (`.open-math/open-policy.json` on the config branch).
3. Open PR titles on `MuncleUscles/pq-ratchets` (base `research`),
   read the same hour; a title gas figure is the author's claim, not a
   checker result.

Definitions: `threshold = frontier - min_step_delta` (a rung must score
at most this), `window = threshold - hard_bound` (how much room exists
between the hardest allowed score and the easiest creditable score).
A negative window means no score can both beat the frontier by the
minimum step and stay at or above the hard bound.

## Results

| target | credited frontier | min step | threshold | hard bound | window | step/frontier |
|---|---:|---:|---:|---:|---:|---:|
| ethfalcon-ntt64-norm-evm | 19,392 | 3,650 | 15,742 | 12,000 | 3,742 | 18.8% |
| mldsa-ntt64-norm-evm | 12,560 | 2,300 | 10,260 | 10,000 | 260 | 18.3% |
| sphincs-fors-wots-evm | 17,037 | 1,380 | 15,657 | 8,000 | 7,657 | 8.1% |
| whir-pcs-fold-evm | 3,899 | 1,280 | 2,619 | 3,000 | **-381** | 32.8% |
| keccak24 | none credited | 64 | - | 1,600 | - | - |
| whir-johnson128-coset8-evm | 3,811 | 630 | 3,181 | 1,500 | 1,681 | 16.5% |
| shake256-keccak-perm-evm | 3,655 | 720 | 2,935 | 2,000 | 935 | 19.7% |
| mldsa-nttfw256-packed-evm | 29,374 | 490 | 28,884 | 6,000 | 22,884 | 1.7% |
| mldsa-nttinv256-packed-evm | 32,951 | 530 | 32,421 | 6,000 | 26,421 | 1.6% |
| mldsa-unpackz256-packed-evm | 23,296 | 770 | 22,526 | 6,000 | 16,526 | 3.3% |
| keccak-f1600-24r-evm | 22,437 | 410 | 22,027 | 12,000 | 10,027 | 1.8% |
| ethfalcon-nttfw512-evm | 51,514 | 5,550 | 45,964 | 12,000 | 33,964 | 10.8% |
| ethfalcon-nttinv512-evm | 71,351 | 5,900 | 65,451 | 12,000 | 53,451 | 8.3% |
| ethfalcon-normalize512-evm | 72,404 | 3,000 | 69,404 | 4,000 | 65,404 | 4.1% |
| ethdilithium-nttfw256-evm | 31,400 | 2,650 | 28,750 | 6,000 | 22,750 | 8.4% |
| ethdilithium-nttinv256-evm | 35,999 | 2,800 | 33,199 | 6,000 | 27,199 | 7.8% |
| ethdilithium-bitunpack-evm | 4,294 | 1,450 | 2,844 | 2,500 | 344 | 33.8% |
| leanpcs-gf128-mulfield-coset8-evm | 11,740 | 1,600 | 10,140 | 3,000 | 7,140 | 13.6% |
| leanpcs-privacy-piop-sumcheck-evm | 25,710 | 2,750 | 22,960 | 3,500 | 19,460 | 10.7% |
| leansphincs-144bit-wotsc-leaf-evm | 5,716 | 760 | 4,956 | 2,500 | 2,456 | 13.3% |
| ethfalcon-core-evm | 199,529 | 13,000 | 186,529 | 25,000 | 161,529 | 6.5% |

## Findings

1. **One window is empty.** whir-pcs-fold-evm: threshold 2,619 is below
   the 3,000 hard bound, so no artifact can be credited on this target
   under the current enrollment, however good it is. (PR #331 reported
   this single target; the audit confirms it is the only empty window
   among the 20 EVM targets.)

2. **Two windows are nearly closed.** mldsa-ntt64-norm-evm has a
   260-gas window [10,000, 10,260] and open PRs #315/#316/#317 already
   claim 10,248, i.e. 12 gas inside the threshold.
   ethdilithium-bitunpack-evm has a 344-gas window [2,500, 2,844] and
   PR #337's WIP claims exactly 2,844. leansphincs-144bit-wotsc-leaf-evm
   shows the same pattern one step wider: PR #290 claims exactly the
   4,956 threshold. On these targets a new entrant must beat an
   already-open claim, not just the credited frontier.

3. **Eight thresholds are already beaten by open PR claims**:
   ethfalcon-normalize512 (24,028 claimed vs 69,404 threshold),
   ethfalcon-core (184,518 vs 186,529), sphincs-fors-wots (14,872 vs
   15,657), mldsa-nttfw256-packed (27,823 vs 28,884),
   mldsa-nttinv256-packed (31,947 vs 32,421),
   leanpcs-privacy-piop-sumcheck (21,924 vs 22,960), plus the two
   near-closed targets above. If those PRs credit, the frontier jumps
   and every threshold in the table moves; work started against today's
   threshold on these targets risks being stranded below the new step.

4. **Ten targets have no open PR below threshold** and are therefore
   the only places where beating the credited frontier by the minimum
   step is currently uncontested: ethfalcon-ntt64-norm (needs <=15,742,
   best open claim 310,570), whir-johnson128-coset8 (<=3,181, best open
   4,634), shake256-keccak-perm (<=2,935, best open 4,756),
   mldsa-unpackz256-packed (<=22,526, best open 33,765),
   keccak-f1600-24r (<=22,027, no open ratchet PR),
   ethfalcon-nttfw512 (<=45,964, best open 154,312),
   ethfalcon-nttinv512 (<=65,451, best open 152,868),
   ethdilithium-nttfw256 (<=28,750, best open 64,910),
   ethdilithium-nttinv256 (<=33,199, best open 72,001), and
   leanpcs-gf128-mulfield-coset8 (<=10,140, best open 11,788).
   keccak-f1600-24r is the only one whose step is under
   2% of its frontier, making it the cheapest uncontested rung in
   relative terms, while ethfalcon-nttinv512 offers the largest
   absolute headroom (53,451 gas of window).

5. **Step size is not proportional to difficulty.** Relative steps
   range from 1.6% (mldsa-nttinv256-packed) to 33.8%
   (ethdilithium-bitunpack) because min_step_delta is fixed at
   enrollment against the baseline while frontiers have fallen 70-97%.
   Targets enrolled with small absolute steps on large baselines
   (the packed ML-DSA pair, keccak-f1600-24r) now credit improvements
   under 2%; targets whose frontier collapsed toward the hard bound
   (bitunpack, whir-pcs-fold, mldsa-ntt64-norm) demand 18-34% or are
   impossible. Re-enrolling min_step_delta as a fraction of the live
   frontier, or retiring empty-window targets, would equalize the
   marginal value of a rung across targets.

## Limitations

Open-PR gas figures are author claims from titles, not checker
verdicts; several may fail preflight or equivalence. The credited
frontier is read from the native ledger at one instant and moves when
open PRs credit. keccak24 has no credited ratchet record, so no
threshold is computed for it. This note establishes no new artifact and
no lower bound; it is a measurement of the enrollment parameters
against the live frontier, intended to direct effort to uncontested
windows and to flag the empty/near-closed windows for re-enrollment.
