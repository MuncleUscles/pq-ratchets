# Codesize, not the gas window, is the binding constraint on most of pq-ratchets: a cap-headroom and deployment-cost audit of all 20 EVM targets

**Track:** `pq-ratchets`, Policy v8. **Kind:** research note (non-formal audit of pinned config + credited artifacts).
**Snapshot:** frontier ledger values as read 2026-12-12 (same snapshot as the admissible-window audit, PR #482); artifact sizes measured from the merged `research/artifacts/*.json` bytecode on `research`.

## Claim in one line

On 11 of the 20 EVM targets the credited frontier artifact already sits within 5% of its
codesize ceiling (9 of 12 explicitly capped targets, plus 2 uncapped targets pressed against
the EIP-170 limit), so the next rung on those targets must be *size-neutral or smaller* —
while on the 8 targets with no `max_codesize`, the exec-gas metric has bought its savings
with 1.6x–8.0x bytecode growth whose deployment cost (200 gas/byte code deposit) the metric
never charges, in the worst case needing ~194 calls just to break even against deploying
the reference.

## 1. Where the caps come from: three regimes, not one policy

Reading `max_codesize` from every `baselines/<target>/target.json` (main) and comparing with
the pinned `reference.hex` length gives three distinct regimes:

| regime | targets | cap rule |
|---|---|---|
| A. cap = reference size | ethdilithium-bitunpack (1,153), ethdilithium-nttfw256 (2,353), ethdilithium-nttinv256 (2,397), ethfalcon-core (4,045), ethfalcon-normalize512 (989), ethfalcon-nttfw512 (2,145), ethfalcon-nttinv512 (2,378) | `max_codesize` equals the reference bytecode length **exactly**, byte for byte, on all 7 |
| B. flat 2,048 | leanpcs-gf128-coset8, leanpcs-piop-sumcheck, leansphincs-wotsc-leaf, shake256-keccak-perm, whir-johnson128-coset8 | cap is 2,048 regardless of reference size (688–1,490 B), i.e. 1.37x–2.98x headroom over the reference |
| C. no cap | ethfalcon-ntt64-norm, keccak-f1600-24r, mldsa-ntt64-norm, mldsa-nttfw256-packed, mldsa-nttinv256-packed, mldsa-unpackz256-packed, sphincs-fors-wots, whir-pcs-fold | only the generic 24,576-byte EIP-170 limit applies |

(The 21st target, `keccak24`, is a circuit with a 250,000-gate artifact cap and is already
proved frozen by the merged AND-gate floor note; it is excluded here.)

The policy note in `.open-math/open-policy.json` states the intent of regime A/B caps:
"max_codesize, a runtime-bytecode cap that blocks straight-line unrolling." Regime C has no
such block. The inconsistency is sharpest inside one kernel family: ML-DSA forward NTT-256
exists twice — `ethdilithium-nttfw256-evm` capped at 2,353 B, and
`mldsa-nttfw256-packed-evm` uncapped, whose frontier is 24,295 B (10.3x the other target's
entire budget). Likewise `whir-johnson128-coset8` is capped at 2,048 B while its sibling
`whir-pcs-fold` is uncapped, and `leansphincs-wotsc-leaf` is capped at 2,048 B while
`sphincs-fors-wots` is uncapped (frontier 10,840 B).

## 2. The frontier is already at the ceiling

For each target I matched the credited frontier metric to its merged submission record and
measured that artifact's bytecode length. Headroom = cap − frontier size.

| target | regime | cap (B) | frontier (B) | headroom | frontier / reference |
|---|---|---:|---:|---:|---:|
| ethfalcon-nttinv512 | A | 2,378 | 2,369 | **9 B (0.4%)** | 1.00x |
| ethdilithium-nttfw256 | A | 2,353 | 2,342 | **11 B (0.5%)** | 1.00x |
| ethfalcon-nttfw512 | A | 2,145 | 2,126 | **19 B (0.9%)** | 0.99x |
| ethfalcon-core | A | 4,045 | 4,021 | **24 B (0.6%)** | 0.99x |
| ethdilithium-bitunpack | A | 1,153 | 1,114 | 39 B (3.4%) | 0.97x |
| ethdilithium-nttinv256 | A | 2,397 | 2,349 | 48 B (2.0%) | 0.98x |
| ethfalcon-normalize512 | A | 989 | 879 | 110 B (11.1%) | 0.89x |
| leansphincs-wotsc-leaf | B | 2,048 | 2,024 | **24 B (1.2%)** | 1.74x |
| leanpcs-piop-sumcheck | B | 2,048 | 2,010 | 38 B (1.9%) | 2.51x |
| whir-johnson128-coset8 | B | 2,048 | 1,947 | 101 B (4.9%) | 1.91x |
| shake256-keccak-perm | B | 2,048 | 1,789 | 259 B (12.6%) | 1.20x |
| leanpcs-gf128-coset8 | B | 2,048 | 1,757 | 291 B (14.2%) | 2.55x |
| mldsa-nttinv256-packed | C | 24,576 | 24,514 | **62 B (0.3%)** | 3.57x |
| mldsa-nttfw256-packed | C | 24,576 | 24,295 | 281 B (1.1%) | 4.43x |
| ethfalcon-ntt64-norm | C | 24,576 | 12,209 | 50.3% | 8.03x |
| mldsa-ntt64-norm | C | 24,576 | 11,390 | 53.7% | 7.87x |
| sphincs-fors-wots | C | 24,576 | 10,840 | 55.9% | 5.90x |
| mldsa-unpackz256-packed | C | 24,576 | 9,328 | 62.0% | 6.06x |
| keccak-f1600-24r | C | 24,576 | 16,196 | 34.1% | 0.68x |
| whir-pcs-fold | C | 24,576 | 3,151 | 87.2% | 1.58x |

Consequences:

1. **9 of 12 capped frontiers are within 5% of the cap; 6 within 2%.** Median capped
   headroom is ~1.9%. On `ethfalcon-nttinv512` (9 B), `ethdilithium-nttfw256` (11 B),
   `ethfalcon-nttfw512` (19 B), `ethfalcon-core` (24 B) and `leansphincs-wotsc-leaf` (24 B),
   not even one unrolled iteration (a PUSH + arithmetic block is typically 10–50 B) fits.
   The next rung there cannot trade size for gas at all: it must find the full
   `min_step_delta` (2,650–13,000 gas) inside a *fixed or shrinking* byte budget —
   241 to 656 gas of step per remaining headroom byte. Any candidate that is even
   25 B larger than the frontier is inadmissible before the checker runs, however fast.
2. **The cap binds in practice, not just at the frontier.** Across all merged artifacts,
   11 of 12 `ethfalcon-nttinv512` artifacts and 11 of 12 `ethdilithium-nttfw256` artifacts
   exceed 90% of cap; the largest merged artifact on 5 capped targets is within 0.2% of cap
   (e.g. exactly 2,353/2,353 B and 2,145/2,145 B). Contributors are already spending the
   whole budget; the constraint is saturated, not slack.
3. Only three capped targets retain real size headroom: `leanpcs-gf128-coset8` (291 B),
   `shake256-keccak-perm` (259 B) and `ethfalcon-normalize512` (110 B). These are the only
   capped targets where a size-for-gas trade is still available to the next rung.

This complements the admissible-window audit (PR #482), which counts rungs left in the
*gas* window `[hard_bound, best − step]`: a target can have 7–13 gas-window rungs left
(ethfalcon-nttfw512, ethfalcon-core) and still be effectively frozen for any design that
needs more bytes. Gas-window arithmetic alone overstates how open those targets are.

## 3. The uncapped regime prices deployment at zero

`exec_gas` measures execution only. Deploying runtime code costs 200 gas per byte
(code-deposit), so a frontier artifact that grew by ΔB bytes over the reference starts
200·ΔB gas in debt and breaks even against deploying the reference only after

    N* = 200 · (frontier_bytes − reference_bytes) / (baseline_gas − frontier_gas)   calls.

| target | growth | extra deposit gas | saving/call vs baseline | break-even N* |
|---|---:|---:|---:|---:|
| mldsa-nttfw256-packed | 5,485 → 24,295 B | 3,762,000 | 19,436 | **194 calls** |
| mldsa-nttinv256-packed | 6,869 → 24,514 B | 3,529,000 | 19,877 | **178 calls** |
| mldsa-unpackz256-packed | 1,539 → 9,328 B | 1,557,800 | 53,296 | 29 calls |
| sphincs-fors-wots | 1,838 → 10,840 B | 1,800,400 | 121,186 | 15 calls |
| mldsa-ntt64-norm | 1,448 → 11,390 B | 1,988,400 | 219,332 | 9 calls |
| ethfalcon-ntt64-norm | 1,521 → 12,209 B | 2,137,600 | 345,876 | 6 calls |
| whir-pcs-fold | 1,996 → 3,151 B | 231,000 | 123,943 | 2 calls |
| keccak-f1600-24r | 23,846 → 16,196 B | −1,530,000 (shrinks) | 18,511 | immediate |

For a verifier kernel deployed once and called thousands of times this is amortised away;
for a per-user/per-signature deployment, or an EIP-170-constrained verifier contract that
must embed the kernel, the two packed ML-DSA NTT frontiers are a net loss for the first
~180–195 calls and cannot be embedded alongside anything else at all (62–281 B left of
EIP-170). The metric as enrolled cannot see this: a hypothetical rung that saved the
490-gas step on `mldsa-nttfw256-packed` by spending the last 281 B would be credited,
while adding 56,200 gas of deposit cost — 115 calls' worth of its own saving.

Note the asymmetry the three regimes create: regime A forbids exactly this trade
(frontier ≤ reference size, deposit never grows), regime B allows it up to 2,048 B
(break-even ≤ ~3 calls on all five), and regime C allows it without limit. Whether a
kernel's gas record is deployment-honest currently depends on which epoch enrolled it,
not on the kernel.

## 4. Recommendations

- **Contributors:** on the five targets with ≤24 B headroom, budget bytes before gas:
  a candidate larger than the frontier artifact is dead on arrival. Size-reducing
  rewrites (shared PUSH constants, runtime-generated masks/tables) are now worth gas
  indirectly, because they buy back unroll room. The three capped targets with
  >100 B headroom (gf128-coset8, shake256, normalize512) are where size-for-gas
  trades remain.
- **Maintainers:** (i) publish frontier headroom next to the frontier gas in `pnp list`,
  since it is now the binding constraint on most capped targets; (ii) consider enrolling
  `max_codesize` on the regime-C targets (at minimum the two packed ML-DSA NTTs, already
  at the EIP-170 wall) or scoring `exec_gas + 200·bytes/amortisation` so the metric
  cannot be bought with unpriced deployment cost; (iii) when re-enrolling frozen targets,
  set the cap deliberately — regime A's cap-equals-reference rule and regime B's flat
  2,048 produce very different optimisation problems for similar kernels.

## 5. Method and reproduction

1. Caps and baselines: `baselines/<target>/target.json` on `main`
   (`max_codesize`, `baseline_value`, `min_step_delta`); reference size = byte length of
   `baselines/<target>/reference.hex`.
2. Frontier gas: credited ledger minimum per target (snapshot 2026-12-12; refresh with
   `pnp list` before relying on exact values — the headroom conclusion is insensitive to
   small frontier moves because sizes, not gas, are the binding quantity).
3. Frontier size: the merged artifact in `research/artifacts/` whose submission record
   claims the frontier metric; size = `(len(bytecode) − 2) / 2`. All 20 EVM targets
   matched uniquely.
4. Break-even: §3 formula with the 200 gas/byte code-deposit cost. It compares deploying
   the frontier artifact vs the reference; it ignores initcode execution and calldata,
   which are second-order here (initcode is ~10 B of CODECOPY/RETURN in both cases).

## 6. Relation to prior notes

PR #482 audits the gas admissibility window; PR #514 measures gas floors/checker walls on
three targets; PR #337 proves one specific unroll exceeds the bitunpack cap; PR #324 bounds
local-rewrite slack on six artifacts. None measures codesize headroom track-wide, identifies
the three cap regimes, or prices the deployment cost the metric ignores. This note is the
size-axis counterpart of PR #482's gas-axis audit.
