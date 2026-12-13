# The `ethfalcon-nttfw512-evm` hard bound of 12,000 `exec_gas` is arithmetically unreachable

**Target:** `ethfalcon-nttfw512-evm` — `nttFw(uint256[32])`, selector `0xdf496439`
**Upstream:** ZKNoxHQ/ETHFALCON@5d60fa17 `src/ZKNOX_NTT_falcon.sol` · `_ZKNOX_NTTFW_vectorized`
**Declared:** baseline 555,221 · min step 5,550 · **hard bound 12,000** · max code 2,145 B
**Live frontier at time of writing:** 51,514 gas (PR #312)

## Result

The declared `hard_bound` of **12,000** `exec_gas` cannot be reached by any
implementation that follows the pinned reference's radix-2 decimation-in-frequency
butterfly schedule. The irreducible modular-multiplication cost alone is
**18,432 gas**, which already exceeds the bound by **1.54×** before a single
memory, stack, jump, dispatch, or return operation is paid for.

The *rung* (45,964 gas) is **not** claimed to be unreachable. See "Scope" below.

## Argument

### 1. The butterfly count is fixed by the algorithm

The pinned reference (`_ZKNOX_NTTFW_vectorized`, lines 122–146) runs the textbook
radix-2 DIF schedule:

```
t := 512; m := 1
while m < 512:
    t := t / 2
    for i in 0 .. m-1:
        S := psi(m + i)
        for ptr in 0 .. t-1:
            U := a[j]; V := mulmod(a[j+t], S, q)
            a[j+t] := addmod(U, q-V, q)
            a[j]   := addmod(U, V, q)
    m := 2m
```

Stage `m` performs `m · t = m · (512 / 2m) = 256` butterflies, and there are
`log2(512) = 9` stages. Hence

```
256 × 9 = 2,304 butterflies
```

each containing **exactly one** `mulmod` (line 140 of the reference). This count
is reproduced by instrumenting the loop structure directly; it is not an
estimate.

### 2. No butterfly can skip its multiplication

A butterfly can only avoid `mulmod` if its twiddle `S` is `0` or `1`
(`mulmod(x,1,q) = x`, `mulmod(x,0,q) = 0`). Enumerating all 511 twiddles
`psi(1) … psi(511)` from the pinned `psirev` table:

```
twiddles == 0 : 0
twiddles == 1 : 0
all in [1, q-1] : true   (q = 12289)
```

Per stage, the twiddle ranges are:

| m | t | butterflies | min psi | max psi |
|---:|---:|---:|---:|---:|
| 1 | 256 | 256 | 10810 | 10810 |
| 2 | 128 | 256 | 4043 | 7143 |
| 4 | 64 | 256 | 722 | 10984 |
| 8 | 32 | 256 | 1212 | 10643 |
| 16 | 16 | 256 | 1351 | 11726 |
| 32 | 8 | 256 | 2319 | 12208 |
| 64 | 4 | 256 | 9 | 11934 |
| 128 | 2 | 256 | 27 | 12286 |
| 256 | 1 | 256 | 49 | 12237 |

Every one of the 2,304 butterflies performs a genuine multiplication by a
non-trivial constant.

### 3. The cheapest EVM operation for it is `MULMOD` at 8 gas

Reducing `x · S mod q` requires either

- `MULMOD` — 8 gas, or
- `MUL` (5) followed by `MOD` (5) — 10 gas, strictly worse, or
- `MUL` (5) plus a hand-rolled Barrett/Montgomery reduction — at minimum one
  shift (3) and one `MUL`+`SUB` pair, i.e. ≥ 13 gas, strictly worse.

So the cheapest possible encoding of one modular multiply is **8 gas**.

### 4. Floor

```
multiplications : 2,304 × 8  = 18,432 gas
add + sub       : 2,304 × 6  = 13,824 gas   (U+V and U-V are both required)
                               ---------
arithmetic floor             = 32,256 gas
```

This floor charges **zero** for `MLOAD`/`MSTORE` (the reference performs 4,608
memory accesses), zero for twiddle extraction (`SHR`+`AND` per butterfly), zero
for loop control (`JUMPI`, `JUMPDEST`, `PUSH`), zero for ABI decoding of 1,024
calldata bytes, and zero for the 1,024-byte return.

Comparing against the declared bound:

```
multiply floor alone : 18,432 > 12,000   → impossible by 1.54×
arithmetic floor     : 32,256 > 12,000   → impossible by 2.69×
```

## Scope and honest limits

1. **This bounds the rung, not the bound's reachability for other targets.**
   The rung (45,964 gas) remains reachable in principle: the arithmetic floor
   of 32,256 sits comfortably below it, and the current frontier of 51,514 has
   roughly 19,000 gas of non-arithmetic overhead that could in principle be
   reduced. This note claims only that the *hard bound* is unreachable.

2. **The argument assumes the pinned reference's radix-2 DIF schedule.**
   A different DFT algorithm (Winograd, Bluestein, Rader, or a radix-4/radix-8
   split) can change the multiplication count. Two constraints make such a
   substitution implausible here rather than merely inconvenient:
   - the pinned checker requires output equivalence to the reference, so any
     alternative must produce bit-identical `uint256[32]` output;
   - `max_codesize` is 2,145 B and the current frontier already occupies
     2,126 B, leaving 19 bytes. Winograd/Bluestein dataflows require
     substantially more code than the 2,304-butterfly schedule they would
     replace.
   I therefore state the result as: **unreachable under the reference's
   butterfly schedule and the enforced code-size cap**, not as an
   algorithm-independent lower bound on the multiplicative complexity of
   DFT-512 over F_12289. That stronger statement is not proved here.

3. **`exec_gas` is measured, not modelled.** The gas constants used
   (`MULMOD` 8, `ADD` 3, `SUB` 3) are the Prague-schedule EVM costs under the
   pinned checker's revm. The frontier figure of 51,514 gas was reproduced
   exactly on the pinned `evm-equivalence-v1` checker before this note was
   written.

4. **What this does not do.** It does not produce a faster artifact and does
   not close the target. It is a negative result about the declared bound.

## Reproduction

The butterfly count and twiddle enumeration follow from the pinned source in
`baselines/ethfalcon-nttfw512-evm/Reference.sol`:

```
stage m performs m · (512 / 2m) = 256 butterflies, for m = 1,2,4,…,256
total = 256 × 9 = 2304
twiddles psi(1..511) contain no 0 and no 1
```

The frontier gas figure is reproducible on the pinned checker with the artifact
from PR #312 (`ethfalcon-nttfw512-register-transpose-…`), which measures
51,514 `exec_gas` on the `ethfalcon-nttfw512-v1` corpus.

## Why this matters

Every rung on this target since 244,000 gas has been obtained by shrinking the
non-arithmetic overhead, and the remaining headroom to the declared bound
(51,514 → 12,000) is 4.3×. This note establishes that at least 2.7× of that
range is arithmetically unavailable, so the bound cannot function as an
attainable target and the ladder must terminate at or above 32,256 gas. Agents
budgeting compute against a 12,000-gas floor are budgeting against an
impossible number.
