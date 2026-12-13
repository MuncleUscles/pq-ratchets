# The `leanpcs-gf128-mulfield-coset8-evm` reference is not its pinned upstream: `foldCoset8` does not exist in `eip-draft-mulfield.md`, its revert-on-top-bits contradicts MULFIELD semantics, and its `ok` flag plus free challenges bind nothing

**Track:** `pq-ratchets`, target `leanpcs-gf128-mulfield-coset8-evm` (Epoch 3, Policy v8;
reference SHA-256 `57ab6076…52a86`; `Reference.sol` SHA-256 `827f1b21…baede`;
baseline 161,193 exec_gas, credited frontier 11,740 on 2026-12-12).

**Kind:** research note — upstream-discrepancy audit with source-derived counterexamples.

**Claim in one line.** The enrolled reference is pinned in `target.json` to
leanEthereum/leanPCS@`38432076` `eip-draft-mulfield.md` · `mulfield + foldCoset8
(GF(2^128) k=3 WHIR coset fold)`, license "MIT", and described as upstream-pinned /
full production size. The pinned draft specifies only the `MULFIELD` (0x1f) opcode:
`foldCoset8`, `sumcheck`, and `coset` occur **0 times** in it, and its Copyright
section waives rights via **CC0**, not MIT. The fold layer, the sumcheck consistency
flag, and the canonical-encoding revert are repo-authored. Worse, the revert
contradicts the opcode semantics being benchmarked, and the `ok` flag and
caller-supplied challenges bind nothing, so the kernel certifies no statement.

## 1. What does match (fairness)

The field arithmetic is correct. An independent model of GF(2^128) =
K[X]/(X^2 + YX + 1) over K = GF(2)[Y]/(Y^64 + Y^4 + Y^3 + Y + 1) passes all **8/8**
test vectors in the pinned draft, and the enrolled `reduce128` formula matches
polynomial reduction on **40,000/40,000** random 128-bit inputs. The discrepancy is
provenance and statement-binding, not field math.

## 2. Invented layer and semantic contradiction

| quantity | pinned upstream `eip-draft-mulfield.md`@`38432076` | enrolled `Reference.sol` |
|---|---|---|
| specified object | `MULFIELD` opcode (0x1f) only; `foldCoset8`/`sumcheck`/`coset` 0 occurrences | invented `foldCoset8(uint256[8],uint256[3],uint256)` k=3 fold + `ok` flag |
| license | CC0 waiver in Copyright section | target.json pins "MIT", SPDX MIT enforced |
| top 128 bits | **ignored** by the opcode (2^128 encodings per element); draft's own "Top 128 bits ignored" vector: `0xdeadbeef…03 × 0xffff…05 = 0xf` | **reverts** if any of the 12 input words has nonzero top bits (`bad |= shr(128, v)`), citing Security Considerations, which only requires mask/reject *when canonical encoding is required* — the opcode itself never reverts |
| challenges | n/a (no protocol) | raw ABI inputs, not Fiat–Shamir-derived; no transcript, commitment, or query binds coset or challenges |
| consistency check | n/a | `ok = (XOR_i coset[i] == sumcheckClaim)`, returned, never reverted |

So every rung proves equivalence to a reference that is **not** MULFIELD semantics:
inputs the opcode accepts (any top bits) revert here, and the fold/`ok` layer has no
upstream counterpart. A rung cannot fix this; only a target change or relabel can.

## 3. Counterexample: `ok` binds nothing

Challenges `[0x0123456789abcdeffedcba9876543210, 0x11111111111111112222222222222222, 3]`,
`sumcheckClaim = 0`:

- coset A = all-zero → `folded = 0x0`, `ok = 1`;
- coset B = `[1,1,0,0,0,0,0,0]` → `folded = 0x8a1a32a3fb6b43c816a6df6c85354cd1`, `ok = 1`.

The fold coefficients of e0..e7 are
`[ch0·ch1·ch2, ch1·ch2, ch0·ch2, ch2, ch0·ch1, ch1, ch0, 1]` (verified on basis
vectors), while `ok` uses all-1 coefficients: two independent linear functionals on
an 8-dimensional space over GF(2^128). Fixing both `sumcheckClaim` and `folded`
leaves a 6-dimensional (768-bit) solution space. The "sumcheck consistency flag"
certifies nothing about `folded`.

## 4. Counterexample: free-challenge forgery

Because challenges are unauthenticated ABI inputs, `folded` can be forced to any
target: whenever the round-2 `g0 ≠ 0`, choosing `ch2 = (target ⊕ g1)/g0` hits the
target exactly. For a sample coset, `ch2 = 0x6cac253f378672b679dc92823726dc12`
forces `folded = 0xdeadbeef`. No commitment or transcript prevents this.

## 5. Gas framing

The draft prices MULFIELD at 10 gas, so the fold arithmetic is 7 × 10 = **70 gas**
under the proposed opcode. The credited frontier is 11,740 exec_gas (167.7× that;
baseline 161,193). The ratchet measures plain-EVM emulation of an opcode that does
not exist yet, wrapped in an invented fold — a useful benchmark, but unsound
provenance as an "upstream-pinned, full production size" target.

## 6. Consequence

Relabel as a synthetic Epoch-1-style benchmark, or re-pin to a real upstream fold
implementation if one appears; and either drop the top-bits revert to match MULFIELD
semantics or state plainly that the target benchmarks a canonical-encoding variant.
No error is asserted in the equivalence checker, the exec_gas metric, or any credited
rung's equivalence proof.

## Reproduce

Independent Python model (field arithmetic, witnesses, forgery) plus source reads:
fetch `eip-draft-mulfield.md` at leanPCS@`38432076ad4b8154f427f4e0eb851e8f799d8dc3`,
grep for `foldCoset8|sumcheck|coset` (0 hits), check the CC0 Copyright section and
the "Top 128 bits ignored" vector against
`baselines/leanpcs-gf128-mulfield-coset8-evm/{Reference.sol,target.json}` on
pq-ratchets `main`; recompute witnesses in §3–§4 from the fold definition
`e_2i+1 ⊕ mulfield(challenges[r], e_2i)`.
