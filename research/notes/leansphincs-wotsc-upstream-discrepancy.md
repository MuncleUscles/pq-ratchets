# The `leansphincs-144bit-wotsc-leaf-evm` reference is not its pinned upstream, and its 32-bit encoding is second-message forgeable in about 2^32 hashes

**Track:** `pq-ratchets`, target `leansphincs-144bit-wotsc-leaf-evm` (Epoch 3, Policy v8
`8f4edd4e…a078`; `reference.hex` SHA-256 `6cf00f1f…3cd6`; `reference_hash` `e7b9f9c3…bef2`).

**Kind:** research note — a reproducible upstream-discrepancy audit with a concrete,
checker-replayable counterexample.

**Claim in one line.** The enrolled reference is advertised as leanVM@`b813e679`
`formal/Statement/LeanSphincs.lean` · `Verification.otsLeaf` at "full production size", "144-bit
/ 18-byte node". It matches that function in *no* scheme parameter: upstream is n = 16 bytes,
v = 64 chains, target sum T = 128, a 128-bit encoding; the reference is n = 18, v = 16, T = 24,
a 32-bit encoding. Because the encoding commits to only 32 bits, a single valid leaf opening for
one encoded message is *also* a valid opening for a second message whose 16 base-4 digits
coincide — found by scanning the 2^32 counter space (about one expected collision per message).
I constructed such a pair and replayed it: the enrolled reference bytecode and the live frontier
both return the identical `(otsLeaf, validSum = 1)` for two distinct messages under one set of
chain values.

## 1. Discrepancy table (every row read from source at the pinned commits)

| quantity | upstream leanVM@`b813e679` | enrolled `Reference.sol` |
|---|---|---|
| digest / node width n | 16 B — `digestBits := 128`, `Trunc_16` (HashSignatures.lean) ; crate `N = 16` ; doc `n = 16` | 18 B — `bytes18`, `TOP_144_MASK`, `LOW_112_MASK` |
| chains v | 64 — `chainCount := 64` ; crate `V = 64` | 16 — `new bytes(16 * 18)`, loop `i < 16` |
| digit width w | 2 — `winternitzBits := 2` | 2 — `>> (254 - 2*i)) & 3` |
| target sum T | 128 — `targetSum := 128` ; crate `TARGET_SUM = 128` | 24 — `validSum = (digitSum == 24)` |
| encoding bits v·w | 128 | 32 |
| non-codeword semantics | `decodeDigest … else none` → `otsLeaf` returns `none` → `Ver` = false | returns a leaf with `validSum = false`, never reverts |
| chain steps per leaf | exactly (2^w−1)v − T = 64 (doc §costs: "walks … 64 chain steps per layer") | 48 (all 3 steps of all 16 chains, with a per-step mask select) |
| `F` / `enc` / `T_v` Keccak input | 64 / 68 / 1,072 B | 68 / 72 / 338 B |
| full signature | 7,740 B (doc "Signature: 7740 bytes") | n/a — this kernel is a single WOTS+C leaf, not the whole verifier |

`tools/audit.py` reads `LeanSphincs.lean`, `HashSignatures.lean`, the Rust crate `lib.rs`, the
spec `main.tex` (all at `b813e679`) and the enrolled `Reference.sol` / `target.json`, pins them by
SHA-256, and prints this table. It also recomputes the codeword count by coefficient extraction:
upstream has 2^114.16 codewords over 128 bits; the reference 379,061,020 ≈ 2^28.50 over 32 bits.

So the enrolled kernel is not upstream's `otsLeaf`. It is a *down-parameterized surrogate*: one
WOTS+C leaf at v = 16, T = 24, n = 18 (the "144-bit" width lives only in the node size, not in the
security parameter v·w). The `target.json` `upstream` block nonetheless pins
`leanEthereum/leanVM@b813e679 … Verification.otsLeaf`, and the README calls it "full production
size". These descriptions are unsound for this artifact.

## 2. Why 32 encoding bits is forgeable, exactly

The reference leaf is a pure function of (pubSeed, ADRS, msgDigest, counter, chainValues). The
message and counter enter the computation *only* through the 16 base-4 digits
`d_i = (enc >> (254 − 2i)) & 3`, where `enc = keccak256(seed18 ‖ ADRS_enc ‖ msg18 ‖ BE32(ctr))`.
The digits are the top 32 bits of `enc`. The returned `otsLeaf` is
`T_l(seed, ADRS_leaf, y_0‖…‖y_15)` where each `y_i` is `chainValues[i]` advanced by `3 − d_i`
steps. Therefore:

> If two inputs (M, c) and (M′, c′) produce the **same 16 digits**, then for *any* fixed
> `chainValues` they produce the **same** `otsLeaf` and the **same** `validSum`.

The 16 digits are a 32-bit function of the first four bytes of a Keccak-256 output. For a fixed
target digit-string (here, the honest message's digits) and a second message M′ ≠ M, scanning the
2^32 counter space `c′` gives an expected 2^32 · 2^−32 = 1 collision. This is a classic
Winternitz "no checksum / short encoding" break: WOTS+C replaces the Winternitz checksum with the
fixed-sum code, and the signer is allowed to *search* counters for a codeword — but the verifier
leaf reveals nothing beyond those 32 bits, so a 32-bit encoding gives 32-bit second-message
resistance at the leaf, not the 128 bits of upstream.

Scope: this is a property of the enrolled surrogate's parameters (v·w = 32), not of leanSPHINCS,
whose v·w = 128. It bounds the *leaf kernel in isolation*; the full hypertree composes 3 layers
and binds the message through `H_msg`/FORS as well. The note does not claim the deployed scheme is
broken. It claims the enrolled artifact does not carry the security of the function it is pinned
to, and that "full production size" is false for it.

## 3. The counterexample (reproducible, and replayed on the pinned bytecode)

Fix pubSeed = `keccak("rnote seed")[:18]`, ADRS = (layer 0, tree 5, keyPair 17),
chainValues[i] = `keccak("rnote chain i")[:18]`, and message M = `keccak("rnote msg")[:18]`.

- Honest: counter **4** gives digits `1312130213003310` (sum 24 = codeword), opening 24 chain
  steps, `validSum = 1`.
- Forged: M′ = M with its last byte flipped (`…98ce` → `…98cd`), M′ ≠ M. A C/OpenMP scan
  (`tools/forge_search.c`) of the 2^32 counters found counter **3389799416** giving the identical
  digit-string `1312130213003310`.

Replaying both calldata strings (`tools/ref_trace.py`) on revm (anvil 1.7.1, Prague) against the
pinned `reference.hex` and against the live frontier artifact
(`wotsc144-stack-chain-mask`, 5,716 gas) yields, for both contracts:

```
M  = 0x…98ce counter 4           -> otsLeaf 0xa1a1a89f4acdb05c068f1bd4fe2a0b0841bc, validSum 1
M' = 0x…98cd counter 3389799416  -> otsLeaf 0xa1a1a89f4acdb05c068f1bd4fe2a0b0841bc, validSum 1   (identical)
```

Two distinct messages, one set of chain values, the same accepted leaf. The search is cheap: the
2^32 sweep completes in ~3 min on 24 cores (self-test: it recovers counter 4 and a second
same-codeword counter 2,693,304,579 for M, confirming the collision density matches the predicted
≈1 per 2^32).

## 4. Independent model, validated against upstream's own KATs

`tools/upstream_model.py` is an independent Python transcription of upstream's *full*
`Verification.verify` (message digest, FORS, the 3-layer hypertree, WOTS+C `otsLeaf` with
`none`-on-non-codeword). Run against all 26 upstream verify known-answer vectors
(`crates/lean_sphincs/tests/lean_sphincs/ethlib/verify`, SHA256SUMS-checked), it reproduces the
expected `true`/`false`/`null` on every one, including the three valid, nineteen tampered/wrong,
and four malformed-length cases. This establishes that the parameters in the table are the ones
upstream actually verifies with (v = 64, T = 128, n = 16, 64 steps/leaf, `F`/`enc`/`T_v` =
64/68/1072 B), so the reference's 68/72/338-B inputs and 48 steps are genuinely a different
function.

## 5. Consequence for the track

- The `exec_gas` frontier remains valid as an equivalence to *this* reference; nothing here is a
  faster artifact. But the target's stated provenance ("upstream `otsLeaf`, full production size,
  144-bit") is incorrect: it is a v = 16 / T = 24 / 32-bit-encoding surrogate.
- Any downstream consumer treating a credited rung as "an audited piece of leanSPHINCS at
  production security" is misled: the leaf kernel has 32-bit second-message resistance, four
  billion times below the scheme it names, and returns a leaf (not a rejection) on non-codewords,
  unlike upstream's `otsLeaf`/`Ver`.
- Fixing provenance requires a target change (re-pin to the real v = 64 / T = 128 leaf, or relabel
  the surrogate and drop the "full production size" / upstream-function claim), not a new rung.

## 6. Reproduce

Reproduction tools (`tools/*`) are pinned at https://github.com/misaka-eth/pq-ratchets/tree/9b65c4130183275447c9aed72d049a960af76e58/tools .


```
# 1. parameter audit + codeword counts (reads pinned sources)
python3 -I tools/audit.py upstream <pq-ratchets>/baselines/leansphincs-144bit-wotsc-leaf-evm
# 2. independent model vs all 26 upstream verify KATs
python3 -I tools/upstream_model.py upstream/kat/verify/*/
# 3. forgery search (M' = M last byte 0xcd): prints counter 3389799416
gcc -O3 -march=native -fopenmp -o tools/forge_search tools/forge_search.c
tools/forge_search <prefix68hex> 767270f4
# 4. replay honest + forged on reference.hex and frontier (anvil/Prague)
python3 -I tools/ref_trace.py anvil <pq-ratchets>/baselines/.../reference.hex frontier.art.json cd:3389799416
```

All load-bearing numbers are machine-checked: the SHA-256 pins in `audit.py`, the 26/26 KAT match,
the found counter, and the byte-identical `(otsLeaf, validSum)` on both the pinned reference and
the live frontier.

## 7. Limitations

- The forgery is a property of the enrolled kernel's parameters (v·w = 32) in isolation. It is
  **not** a break of leanSPHINCS, whose encoding is 128-bit; the deployed verifier also binds the
  message through `H_msg` and the hypertree, which this single-leaf target omits.
- "About 2^32 hashes" is the expected cost of one second-message leaf collision for a chosen M′;
  it is an average, witnessed once here, not a worst-case bound, and it assumes the attacker reuses
  the honest chain values (a signature-reuse / message-substitution setting), not a from-scratch
  key forgery.
- The discrepancy and security claims are about *provenance and labeling* of the enrolled artifact
  versus the pinned upstream function; they do not assert any error in the equivalence checker, the
  gas metric, or any credited rung's equivalence proof.
- Sources are limited to the two pinned repositories (pq-ratchets config @ `16f2a92f`,
  leanVM @ `b813e679`), their KAT vectors, and FIPS 205 / the leanSPHINCS spec `main.tex`; this is
  not an exhaustive literature review of Winternitz encoding attacks, and the underlying
  short-encoding collision fact is proved directly here rather than cited.
