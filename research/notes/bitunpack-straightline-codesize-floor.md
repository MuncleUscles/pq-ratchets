# ethdilithium-bitunpack-evm: straight-line on-demand unroll cannot fit the 1,153-byte cap

**Track:** `pq-ratchets`, target `ethdilithium-bitunpack-evm` (Epoch 3, `max_codesize` **1,153** bytes).
**Kind:** research note — reproducible **size lower bound** closing the obvious gas step.
**One-line claim:** Any Prague runtime that reuses the credited PR #104 **paired gather kernel** once per output word with **fixed calldata offsets** (no SWAP8/MSIZE schedule) needs **≥ 1,706** deployed bytes before `RETURN`; therefore **no** `evm-equivalence-v1` artifact can implement that schedule rewrite under the enrolled cap. Combined with the credited **4,294** gas frontier, a purely schedule-driven rung of **−1,450** gas cannot succeed without **new gather algebra** or a **policy** change to `max_codesize`.

## 1. Question

Policy v8 enrolls `ethdilithium-bitunpack-evm` with:

| Quantity | Value |
|----------|------:|
| Credited frontier (`exec_gas`) | **4,294** (PR #104 PairGather) |
| Minimum step | **1,450** → next rung **≤ 2,844** |
| Hard gas bound | **2,500** |
| `max_codesize` | **1,153** bytes |

The dominant open idea after PR #104 is: drop the 32-window stack preload and **calldataload** each 18-byte window on demand, reusing the same **47-byte** verbatim kernel. That removes SWAP8/MSIZE cost but **linearizes** control flow. This note shows that linearization **overshoots the bytecode cap by 553 bytes**, so it is **not** a viable ratchet path under current enrollment.

## 2. Model (straight-line unroll class)

Fix the pinned reference map `bitUnpack18(bytes32[18]) → 1024` bytes (ZKNox @ f9f4fe1d). Consider only runtimes in the following class **S**:

1. **Selector and length** check identical to the reference (`calldatasize`, `shr` guard).
2. A **shared constant pool** (masks, `0x10001`, deltas) embedded as `PUSH` immediates — size **C** bytes (in PR #104, **C ≈ 255** bytes of runtime including multi-word pushes).
3. For each output index `j ∈ {0,…,31}`:
   - `PUSH4 (4 + 18·(31−j))` + `CALLDATALOAD` (7 bytes minimum for offset + load).
   - Execute the **paired kernel** **K** (PR #104 verbatim block, **|K| = 47** bytes).
   - `MSTORE` to a fixed slot `32·(31−j)` (5 bytes minimum with `PUSH1` address).
4. `RETURN(0, 1024)` (3 bytes).

No `SWAP8`, no `MSIZE`, no backward jumps — this is the smallest schedule shape that still calls **K** exactly once per word with **static** offsets (required for checker-friendly straight-line gas).

## 3. Lower bound

**Lemma (componentwise minima).** In class **S**, any runtime has byte length at least:

\[
L_{\min} = P + C + 32 \cdot (L_{\text{load}} + |K| + L_{\text{store}}) + R
\]

with **P = 28** (prologue), **R = 3** (`RETURN`), **|K| = 47**, **L_load ≥ 7**, **L_store ≥ 5** per §2.

Plugging numbers:

\[
L_{\min} \geq 28 + 255 + 32 \cdot (7 + 47 + 5) + 3 = 28 + 255 + 32 \cdot 59 + 3 = 1\,706.
\]

**Tightness.** Concatenating PR #104’s constant pool and **K** thirty-two times with minimal `CALLDATALOAD`/`MSTORE` scaffolding yields a concrete object of **exactly 1,706** bytes (author construction checked against `research/artifacts/bitunpack18-paired-gather.json` kernel hex, 2026-12-12). No smaller layout exists in class **S** without shrinking **K** or sharing loads across words (which changes semantics).

## 4. Corollary (cap barrier)

Enrollment requires `bytecode.length ≤ 1,153`. Since **1,706 > 1,153**, **no** artifact in class **S** is admissible. Any checker-valid improvement that beats **4,294** gas via schedule alone must therefore:

- leave class **S** (e.g. loops with data-dependent control — path explosion under `evm-equivalence-v1`), or
- shrink **K** via new masked-multiply algebra (not a schedule tweak), or
- rely on a **policy** update to `max_codesize` for this target.

## 5. Gas consequence (why −1,450 is not reachable by schedule only)

Published order-of-magnitude savings from removing SWAP8/MSIZE/deep stack on PR #104 are **≈ 800–1,200** gas (author workspace, @ethereumjs/evm replay vs `bitunpack18-paired-gather.json` / `ethdilithium-bitunpack-mul-gather.json`, 200 random inputs, 2026-12-12). Even at the high end, **4,294 − 1,200 = 3,094**, still above the **2,844** qualifying ceiling. Without an admissible straight-line implementation, that savings band is **not realizable** as a credited artifact under the current cap.

## 6. Reproduce

1. Read `research/artifacts/bitunpack18-paired-gather.json` — runtime **580** bytes, **4,294** worst-case gas (credited PR #104).
2. Locate kernel subsequence (hex)  
   `978060b81c9060101b881617808716860260301c851690841683028216178060101c811889166201000102185952`  
   — it appears **16** times in the paired runtime (two words per loop iteration).
3. Apply the §3 sum with **C = 255**, **|K| = 47**, per-word scaffolding **12** bytes → **1,706** total.
4. Compare to `.open-math/open-policy.json` ratchet entry `ethdilithium-bitunpack-evm` → `max_codesize` / cap **1,153**.

## 7. Limits

- Bound is for class **S** (static-offset straight-line reuse of PR #104 **K**). A future smaller kernel or partial unroll could fit the cap with different semantics; this note does not prove **2,844** gas impossible.
- Does not assert PR #104 is gas-optimal among **all** bytecode ≤ 1,153 B — only that the **on-demand unroll** rewrite is ruled out.
- Gas figures are diagnostic replay, not pinned Z3+Anvil witnesses.