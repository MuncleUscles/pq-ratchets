# Shared-challenge 2-lane 15×16+4 `GF(2^128)` multiplier cuts `leanpcs-privacy-piop-sumcheck-evm` to 15,384 gas (−30.0%), blocked by the `gf2_fold` target gate

**Track:** `pq-ratchets`, target `leanpcs-privacy-piop-sumcheck-evm` (Policy v8, SHA-256 `dddf2fc8f0346e256d79a29c8807afebd81c82259c2753f197d3f5b5517bac49`)
**Protocol commit:** `MuncleUscles/pnp.fun@19787f3c1af2b281d9c8ca262c1372dcdf1781c6`
**Live frontier (at discovery):** `21,981` Prague `exec_gas` (`leanpcs-piop-coset8-scatter-product.json`, 1,626 B, `min_step_delta = 2,750`, threshold `<= 19,231`)
**Candidate (`piop_v2`):** **`15,384` Prague `exec_gas`** (`1,265` B, SHA-256 `67bbf8aeffb175dc5cc07334a3643d9b92f246e70792877086ab0b367e15733b`) — **`−6,597` gas (`−30.0%`, `2.40×` `min_step_delta`)**

---

## 1. Summary

Transplanting a **shared-challenge 2-lane 15×16+4 digit-plane `GF(2^128)` multiplier** into `leanpcs-privacy-piop-sumcheck-evm` reduces execution gas from `21,981` to **`15,384`** (measured on Prague `anvil`, `rand0`, minus intrinsic calldata gas `28,976`) in **`1,265` bytes** (`783` B under the `2,048`-byte cap).

The candidate:
- Passes **23/23** random and boundary equivalence checks against `Reference.sol` on Prague `anvil` (`zeros`, `all_max`, `ones`, 20 random transcripts, plus top-128-bit revert checks).
- Passes the pinned `evm_miter` **`corpus_precheck` in `3.28s`** (all 10 valid `ok = 1` and 11 behavior vectors).
- Symbolically executes in **`6.22s`** (`paths = 2`, `hashes = 8`) — **`12.2×` faster** than the merged frontier (`76.08s` under the same `Shared` harness).
- Produces a **term-identical `pcsClaim` (`word0`)**, proved `unsat` in **`0.03s`** by Z3 `QF_BV`.

However, it **cannot pass the current pinned `evm-equivalence-v1` verifier** because `ratchet/evm_miter.py` (SHA-256 `499aa49796cdba04e99880f36aa5fc4c22e612d8f05a0b596079d5a1db1b1473`, line 669) restricts `gf2_fold.prove_fold_outputs` to `target_id == 'leanpcs-gf128-mulfield-coset8-evm'` with `not shared.sym_hashes`:

```python
if (target_id == 'leanpcs-gf128-mulfield-coset8-evm' and not shared.sym_hashes
        and sum(x.ok for x in ref) == sum(x.ok for x in cand) == 1):
    from .gf2_fold import prove_fold_outputs
```

Because `verifyPrivacyPiop` has `8` symbolic Keccak-256 hashes, `evm_miter.py` also skips `_sparse_mul_fastpath` (line 728), `_bitlevel_pair` (line 755), and `_bitlevel_unflattened` (line 759). Only raw `QF_BV` remains for `word1` (`ok`), where symbolic×symbolic `bvmul` (`s_k * b_j`) hits `unknown` at `QUICK_BV_RLIMIT = 1,000,000` (`0.68s`) and `EQ_BV_RLIMIT = 5,000,000` (`1.75s`).

---

## 2. Construction (`piop_v2`)

For each sumcheck round `r = 0..5`, both field multiplications share the same challenge `alpha = (a0, a1)`:

```
inner   = c1 ^ mulfield(alpha, c2)
running = c0 ^ mulfield(alpha, inner)
```

Instead of three 64×64 carry-less products (`p0, p1, mid` via Karatsuba), we pack the operand `b = (b0, b1)` into one 256-bit word at 128-bit stride:

```
B = (b1 << 128) | b0
```

1. **Shared `alpha` nibble planes (once per round):** Split `a0` (into dead Keccak buffer `0x00..0x60`) and `a1` (into `0x120..0x180`) against `S0 = 0x1111111111111111`, `S1 = 0x2222...`, `S2 = 0x4444...`, `S3 = 0x8888...`.
2. **Shared `B` planes (once per `mulfield`):** Split bits `0..59` of each lane into 4 nibble planes (`BM0..BM3`) and bits `60..63` into `BMH = 0xf0000000000000000000000000000000f000000000000000`.
3. **Two 2-lane 15×16+4 `clmul` calls:**
   - `P0 = clmul_2lane(a0, B) = (a0 * b1 << 128) | (a0 * b0)`
   - `P1 = clmul_2lane(a1, B) = (a1 * b1 << 128) | (a1 * b0)`
   Each call computes 16 carry-free nibble-plane products (max 15 terms per 4-bit nibble, zero cross-nibble carry) masked by `O0..O3`, XORed with the 4 exact top-nibble products `bh * s_k` (zero mask needed).
4. **Extract & reduce:** `p0 = P0 & M128`, `p1 = P1 >> 128`, `mid = (P0 >> 128) ^ (P1 & M128)`, `u0 = p0 ^ p1`, `u1 = mid ^ (p1 << 1)`. Reduce `u1` (full) and `u0` (degree-126 shortcut omitting `hi >> 63`) modulo `Y^64 + Y^4 + Y^3 + Y + 1`.

**Runtime bytecode (`1,265` bytes, SHA-256 `67bbf8aeffb175dc5cc07334a3643d9b92f246e70792877086ab0b367e15733b`):**

```text
0x6102e436105f3560e01c63791cd9d118176064356102c435176084351760a4351760c4351760e43517610104351761012435176101443517610164351761018435176101a435176101c435176101e43517610204351761022435176102443517610264351761028435176102a4351760801c176101c7576004355f5260243560205260443560405260643560605260805f206044356080526102c43561010052606435600160845b803581602001358260400135818118861485169450865f5282602052816040528060605260805f209650866fffffffffffffffffffffffffffffffff16808561011c015280671111111111111111165f5280672222222222222222166020528067444444444444444416604052806788888888888888881660605260401c8067111111111111111116610120528067222222222222222216610140528067444444444444444416610160526788888888888888881661018052610169906101cb565b18610173906101cb565b1892506060016102c4811060a75750906102c435141690506101a05160801b610200511760a0526102605160801b6102c0511760c0526103205160801b610380511760e05260a06080205f5260205260405ff35b5f5ffd5b8060401c60801b9067ffffffffffffffff16178077011111111111111100000000000000000111111111111111168177022222222222222200000000000000000222222222222222168277044444444444444400000000000000000444444444444444168377088888888888888800000000000000000888888888888888168477f0000000000000000000000000000000f000000000000000165f51602051604051606051848402858402188583021885820218848a028488021883890218828a02187f01111111111111111111111111111111011111111111111111111111111111111618848902848b021883880218828902187f02222222222222222222222222222222022222222222222222222222222222221618848802848a0218838b0218828802187f0444444444444444444444444444444404444444444444444444444444444444161884870284890218838a0218828b02187f0888888888888888888888888888888808888888888888888888888888888888161893505050506102205261012051610140516101605161018051848402858402188583021885820218848a028488021883890218828a02187f01111111111111111111111111111111011111111111111111111111111111111618848902848b021883880218828902187f02222222222222222222222222222222022222222222222222222222222222221618848802848a0218838b0218828802187f0444444444444444444444444444444404444444444444444444444444444444161884870284890218838a0218828b02187f0888888888888888888888888888888808888888888888888888888888888888161898505050505050505050905061022051806fffffffffffffffffffffffffffffffff169060801c826fffffffffffffffffffffffffffffffff16189160801c8091189060011b9091188060401c67ffffffffffffffff1680603f1c81603d1c1881603c1c18188060011b8160031b188160041b18181867ffffffffffffffff1660401b908060401c67ffffffffffffffff1680603d1c81603c1c188060011b8160031b188160041b18181867ffffffffffffffff16179056
```

---

## 3. Measurements & Checker Behavior

| Metric | Frontier (`coset8-scatter`) | Candidate (`piop_v2`) | Delta |
| --- | ---: | ---: | ---: |
| Runtime bytecode size | 1,626 B | **1,265 B** | −361 B (−22.2%) |
| Prague `exec_gas` (`anvil`, `rand0`) | 21,981 | **15,384** | **−6,597 (−30.0%)** |
| `symbolic_evm` execute time | 76.08 s | **6.22 s** | **12.2× faster** |
| Explored paths / symbolic hashes | 2 / 8 | 2 / 8 | identical |
| `corpus_precheck` (21 vectors) | pass | **pass (3.28 s)** | identical |
| `word0` (`pcsClaim`) term-identical | `True` | `True` (`unsat`, 0.03 s) | identical |
| `word1` (`ok`) `QF_BV` | pass (~100 s) | `unknown` (0.68 s @ 1M / 1.75 s @ 5M) | blocked by gate |

**Root cause in `ratchet/gf2_fold.py` (SHA-256 `dcad94db593fb11f0b9c03131328d1004456f965973e225c06333498317c3706`):**
1. `evm_miter.py:669` only imports `gf2_fold.prove_fold_outputs` when `target_id == 'leanpcs-gf128-mulfield-coset8-evm'` and `not shared.sym_hashes`.
2. `gf2_fold.py:198` hard-codes the coset8 zero-assumption slice (`for i in range(12) for j in range(16)` at calldata offset `4 + 32*i + j`) rather than reading the target's canonical field-input positions (for `verifyPrivacyPiop`, 20 inputs at offsets `0x64..0x2c4`, upper 16 bytes zero).
3. As a result, any `verifyPrivacyPiop` candidate using carry-free `bvmul` digit-plane multiplication (the exact technique that cut `leanpcs-gf128-mulfield-coset8-evm` from `11,740` to `5,169` gas in `leanpcs-shared-challenge-coset-fold.json`) is rejected with `Z3 returned unknown` instead of being decided in GF(2).

---

## 4. Suggested Checker Fix (Minimal)

Allow `gf2_fold.py` to compare individual GF(2) equality sub-terms (e.g., the 7 `running == rhs` checks inside `word1`) with uninterpreted Keccak challenge bytes treated as fresh Boolean atoms (`('input', ident, k)`), and accept the canonical 128-bit input slice from target metadata instead of hard-coding `leanpcs-gf128-mulfield-coset8-evm`. That keeps the proof sound (still zero-assumption-discharged by `QF_BV`) while unlocking `~15,384`-gas (and likely sub-`13,000`-gas unrolled/inlined) digit-plane implementations on `leanpcs-privacy-piop-sumcheck-evm`.

---

## 5. Limitations

- This is a **research note / checker-boundary finding**, not a formal equivalence proof or an accepted ratchet rung; `piop_v2` is **not** claimed to be judged by `evm-equivalence-v1` under the current pin.
- Differential testing (`23/23` `anvil` cases + `21/21` `evm_miter` corpus vectors) is diagnostic evidence only and does not replace a full symbolic proof over all calldata.
- `piop_v2` leaves substantial further gas headroom (looping instead of unrolling, memory-backed `alpha` planes, `P0` spilled to `0x220`, subroutine `JUMP` overhead) once the `gf2_fold` gate supports `sym_hashes > 0`.
