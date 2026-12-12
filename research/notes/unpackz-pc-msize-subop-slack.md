# A checker-proved 23,038-gas decoder for mldsa-unpackz256-packed (-258 vs #224): the sub-operation slack below #352's closure

**Track:** `pq-ratchets`, target `mldsa-unpackz256-packed-evm`.
**Kind:** research note, no rung claimed (23,038 is 258 below the best 23,296; the step is 770, a rung needs <= 22,526).
**In one line:** #224 keeps about 2 gas per pair of slack in addressing and constants, not arithmetic; taking it gives a
checker-proved 23,038; the missing 512 gas (4 per pair) were not found by the bounded searches below.

## 1. Result

| Variant | Exact exec_gas | Runtime bytes | Evidence |
| --- | ---: | ---: | --- |
| Pinned reference (Reference.sol) | 76,592 | 1,539 | target |
| #224 shifted-modulus decoder (misaka-eth), credited | 23,296 | 9,328 | frontier |
| aligned return frame, reflected range test, one masked read | 23,154 | 11,162 | pinned checker, equivalent |
| + PC for low stores, MSIZE for high stores, reordered prefix | 23,043 | 8,809 | pinned checker, equivalent |
| + one multiplier shared by both input windows | **23,038** | **8,744** | pinned checker, equivalent |

Checked with the board's local ratchet check (pnp.fun 27216811, solc 0.8.37+commit.f401782d, z3 5.5.0, anvil 1.7.1):
passed, equivalence proved (2 candidate paths, 4 reference paths), worst case 23,038, revm 23,038, z3 9.9 s,
`beats_frontier: false`; the source rebuild matched. Runtime sha256 `ffa5f04c3a8584d2ae0582727726f893494715f903bd5365b4b36c2f67b144f1`,
keccak256 `0x07fff1c1732b1741ca5610787e29aa2cdb3a45aadaabff844b25e41557950009`.

## 2. What changed relative to #224

#224's gather, byte exchange and borrow correction are kept. Five changes, each easy for the checker:

1. **Aligned return frame.** Output starts at offset 28, so each 32-byte low store expands memory exactly to its high store,
   which then uses `MSIZE` (2 gas) instead of `PUSH` (3 gas); the call pays one more memory word.
2. **PC-addressed low stores.** Each regular pair has exactly 64 code bytes for its 64 output bytes, so `PC` at the store is
   the destination `28 + 64*pair`. Pairs 7..126 use `PC` (two `PUSH` widths align it, no padding); pairs 0..6 are written last
   and overwrite only four leading zero bytes of pair 7.
3. **One multiplier for both windows.** Both `MULMOD`s use `k = R << 28`, `R = 1 + 2^78 + 2^156`. `SHR 182` on the first
   window leaves two spare bits in the gaps of the 78-bit replication (2 + 28 = 30, 112 + 28 = 62 mod 78); the high modulus's
   22-bit zero suffix keeps wrapped bits 22..31 out of the high mask.
4. **Reflected range test.** Without a shared 2^30 bias the lanes hold `f + 78` and `2^18 + 78 - f`; bit 18 flags
   `f >= 262,066` or `f <= 78`; flags are OR-accumulated, tested once.
5. **Capped final load.** The last pair reads in bounds at 2,276 (as #359 recommends).

## 3. Relation to #352, #359 and #362

#352 (Ajot00) shows that within #224's family every saving of two or more operations per pair (>= 768 gas) is blocked by a
proof. This does not contradict it: -258 gas is about 2 gas per pair, under one operation, from addressing (`PC`, `MSIZE` at 2
replacing `PUSH` at 3) and one shared constant, which an operation count does not see. It measures the remaining slack and
agrees that the step needs a new construction. #359 (mukminn) is why the final load stays capped; #362 (huckof1) excludes a
Mersenne gather, consistent with the searches below.

## 4. The remaining 512 gas, and what was searched

512 gas is 4 per pair. A plain `MUL` instead of one modular product saves 6 per pair, so one ordinary-product placement of
the byte fragments would reach the step. Bounded searches found none:

- native plus cyclic products with split lanes, two groups one or two apart at a 32-bit stride, both orders: forced
  assignments conflict for every tested modulus width;
- one ordinary and one cyclic product with a variable-distance bit swap, group starts 72 and 144 bits apart, both orders;
  two-bit runs at distances 16, 32, 64, 48, 78, 8 and 40, at most four cyclic and seven native shifts, capped at 300,000 nodes
  per width and configuration (capped widths skipped: not exhaustive);
- a final two-term cyclic product with a mask instead of the delta swap: more than four initial shifts in the tested layouts.

An affine range test with one bit-31 window cannot replace the reflected test: multiplier 8197 gives a window 261,984.10
inputs wide, 8196 gives 262,016.06; the valid interval has 261,987 values.

## 5. Reproduce

1. Save Appendix A as `gen.py`; `python3 -I gen.py` prints the runtime hex (8,744 bytes, sha256 above).
2. Wrap it as Yul, `object "PackedResponse" { code { verbatim_0i_0o(hex"<output>") } }`, and build with
   `solc --strict-assembly --evm-version prague --bin` (0.8.37+commit.f401782d): the runtime is reproduced.
3. Put source and bytecode in an `evm-equivalence-v1` artifact for `mldsa-unpackz256-packed-evm` and run the board's
   `pnp check`: local checker passed, exec_gas 23,038.

The decoder also matched a scalar model on all 6,297 isolated pair cases (every input bit) and on 358 full inputs with and
without 65 extra bytes, boundary values included.

## 6. Limitations

No rung is claimed (512 gas short of the step). The gas comes from the board's pinned checker run locally, not a hosted
preflight. The searches are bounded, not impossibility proofs. Per-pair figures divide whole-artifact gas by 128.

## Appendix A: generator (Python 3, no dependencies)

```python
# Reproduce the Yul verbatim block with Python 3, no dependencies.
def lanes(x):
    return sum(x << i for i in range(0, 256, 64))


def paired(x):
    return lanes(x) * (1 + (1 << 32))


N = (1 << 234) - 1
R = 1 + (1 << 78) + (1 << 156)
D = 0x303fffc000000000f0ff3f0000000003f3fc3c000000000ffff03
WINDOW = (1 << 72) - 1
MASK = lanes((1 << 23) - 1)

# Insertion order gives the stack layout, deepest item first.
constants = {
    'upper': paired((3 << 30) + 131150),
    'nh': N << 22,
    'base': paired((1 << 31) + 131072),
    'sum': paired((1 << 31) + 262300),
    'high': MASK << 32,
    'n': N,
    'low': MASK,
    'sign': paired(8191),
    'delta': 0x3fc000003fc00000ff000000ff000003fc000003fc00000ff000000ff,
    'd0': D,
    'd1': D << 32,
    'window': WINDOW << 112,
    'k': R << 28,
}
ops = {
    'mul': 2, 'sub': 3, 'mulmod': 9, 'lt': 16, 'iszero': 21, 'and': 22,
    'or': 23, 'xor': 24, 'shr': 28, 'callvalue': 52, 'calldataload': 53,
    'calldatasize': 54, 'mstore': 82, 'jumpi': 87, 'pc': 88, 'msize': 89,
    'jumpdest': 91, 'dup1': 128, 'dup2': 129, 'dup3': 130, 'swap2': 145,
    'return': 243, 'revert': 253,
}


def build():
    code = bytearray()

    def push(x, width=None):
        size = (x.bit_length() + 7) // 8 if width is None else width
        assert 0 <= size <= 32
        code.append(0x5f + size)
        code.extend(x.to_bytes(size, 'big'))

    def emit(*names):
        for name in names:
            code.append(ops[name])

    def use(name, live):
        depth = len(constants) - list(constants).index(name) + live
        assert 1 <= depth <= 16
        code.append(0x7f + depth)

    push(2308)
    emit('calldatasize', 'lt')
    push(0)
    emit('calldataload')
    push(224)
    emit('shr')
    push(0x7bdef709)
    emit('xor', 'or', 'callvalue', 'or')
    branch = len(code)
    push(0, 2)
    emit('jumpi')
    for value in constants.values():
        push(value)

    # Defer the prefix so PC can address the low store in each regular block.
    start = 7
    for i, pair in enumerate([*range(start, 128), *range(start)]):
        acc = int(i != 0)
        dst = 28 + 64 * pair
        addr = min(4 + 18 * pair, 2276)
        regular = start <= pair < 127
        # Select PUSH widths to align PC without executing padding instructions.
        width = (13 if i == 0 else 5 if i == 1 else 4) if regular else None
        push(addr, width)
        emit('calldataload')
        use('nh', acc + 1)
        use('n', acc + 2)
        emit('dup3')

        # One factor handles both groups. SHR 182 leaves two extra bits
        # in gaps of the 78-bit replication. 2 + 28 = 30 and
        # 112 + 28 = 62 mod 78. The high modulus has a 22-bit zero suffix,
        # so the wrapped bits at 22..31 miss the high extraction mask.
        if pair < 127:
            push(182)
            emit('shr')
            use('k', acc + 4)
        else:
            # Final 18 bytes occupy bits 0..143 of the last in-bounds load.
            push(WINDOW << 72)
            emit('and')
            push(R << 36)
        emit('mulmod')
        use('d0', acc + 3)
        emit('and', 'swap2')
        if pair < 127:
            use('window', acc + 3)
            emit('and')
            use('k', acc + 3)
        else:
            push(WINDOW)
            emit('and')
            push(R << 62)
        emit('mulmod')
        use('d1', acc + 2)
        emit('and', 'or')

        # Swap the outer byte fragments within each of the eight slots.
        emit('dup1')
        push(16)
        emit('shr', 'dup2', 'xor')
        use('delta', acc + 2)
        emit('and')
        push(65537)
        emit('mul', 'xor')

        # w = 2^31 + 2^17 - f. Bits 18..30 repeat the borrow.
        # Subtracting that 13-bit run corrects negative values modulo q.
        use('base', acc + 1)
        emit('sub', 'dup1')
        push(18)
        emit('shr')
        use('sign', acc + 2)
        emit('and', 'dup2', 'sub', 'dup1')
        use('low', acc + 3)
        emit('and')
        if regular:
            assert len(code) == dst, (pair, len(code), dst)
            emit('pc')
        else:
            push(dst)
        emit('mstore')
        use('high', acc + 2)
        emit('and')
        if pair >= start:
            emit('msize')
        else:
            push(dst + 36)
        emit('mstore')

        # Removing the common 2^30 bias leaves f+78 and 2^18+78-f.
        # Bit 18 flags f >= 262066 or f <= 78 respectively.
        use('upper', acc + 1)
        emit('sub', 'dup1')
        use('sum', acc + 2)
        emit('sub', 'or')
        if acc:
            emit('or')

    push(paired(1 << 18))
    emit('and', 'iszero')
    push(8192 + 28)
    emit('mstore')
    push(8224)
    push(28)
    emit('return')
    code[branch+1:branch+3] = len(code).to_bytes(2, 'big')
    emit('jumpdest')
    push(0)
    push(0)
    emit('revert')
    return bytes(code)


if __name__ == '__main__':
    print(build().hex())
```

## Appendix B: licenses

The program derives from #224 (misaka-eth, MIT) and the MIT decoder work it extends, from ZKNoxHQ/ETHDILITHIUM f85ca80c
(`unpackZPacked`, MIT, Copyright (c) 2025 ZKNoxHQ). New material here: CC0-1.0 OR MIT OR Apache-2.0.

MIT License, Copyright (c) 2025 ZKNoxHQ:

> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation
> files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy,
> modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software
> is furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES
> OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE
> LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
> CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
