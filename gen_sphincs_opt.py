#!/usr/bin/env python3
"""Generator for a straight-line SPHINCS+-style FORS + WOTS + Merkle verification kernel
(target sphincs-fors-wots-evm).  Emits runtime bytecode and a readable assembly listing.

Usage: gen_sphincs.py OUT_ARTIFACT.json [LISTING.txt]
"""
import json
import sys

OPS = {
    'ADD': 0x01, 'SUB': 0x03, 'LT': 0x10, 'GT': 0x11, 'EQ': 0x14, 'ISZERO': 0x15, 'AND': 0x16, 'OR': 0x17,
    'XOR': 0x18, 'NOT': 0x19, 'SHL': 0x1b, 'SHR': 0x1c, 'SAR': 0x1d, 'KECCAK256': 0x20,
    'CALLDATALOAD': 0x35, 'CALLDATASIZE': 0x36, 'POP': 0x50, 'MLOAD': 0x51, 'MSTORE': 0x52, 'MSTORE8': 0x53,
    'JUMPI': 0x57, 'JUMPDEST': 0x5b, 'RETURN': 0xf3, 'REVERT': 0xfd,
}
for _n in range(1, 17):
    OPS['DUP%d' % _n] = 0x7f + _n
    OPS['SWAP%d' % _n] = 0x8f + _n

K, A, L, W, H = 10, 6, 16, 4, 8
NM = ((1 << 128) - 1) << 128
SELECTOR = 0x920c83b2
FORS_TREE, FORS_ROOTS, WOTS_HASH, WOTS_PK, TREE, ROOT = 3, 4, 0, 1, 2, 5
CD_SEED, CD_PKROOT, CD_MD, CD_LEAF, CD_FORS = 4, 36, 68, 100, 132
CD_WOTS = CD_FORS + 32 * K * (A + 1)
CD_AUTH = CD_WOTS + 32 * L
CD_END = CD_AUTH + 32 * H
R = 128  # base of the wide hashing region: [R] pubSeed, [R+32] adrs, [R+64..] roots / chain ends


def adrs(kind, a, b, c):
    return (kind << 192) | (a << 128) | (b << 64) | c


class Asm:
    def __init__(self):
        self.items = []

    def op(self, *names):
        for n in names:
            self.items.append(('op', n))

    def push(self, v):
        self.items.append(('push', v))

    def label_ref(self, name):
        self.items.append(('ref', name))

    def label(self, name):
        self.items.append(('label', name))

    def note(self, text):
        self.items.append(('note', text))

    def assemble(self):
        out, labels, fixups, lines = bytearray(), {}, [], []
        for kind, v in self.items:
            if kind == 'op':
                out.append(OPS[v])
                lines.append(v)
            elif kind == 'push':
                if v == 0:
                    out.append(0x5f)
                    lines.append('PUSH0')
                else:
                    size = (v.bit_length() + 7) // 8
                    out.append(0x5f + size)
                    out += v.to_bytes(size, 'big')
                    lines.append('PUSH%d 0x%x' % (size, v))
            elif kind == 'ref':
                out += b'\x61\x00\x00'
                fixups.append((len(out) - 2, v))
                lines.append('PUSH2 @' + v)
            elif kind == 'label':
                labels[v] = len(out)
                out.append(0x5b)
                lines.append(v + ': JUMPDEST')
            else:
                lines.append('; ' + v)
        for pos, name in fixups:
            out[pos:pos + 2] = labels[name].to_bytes(2, 'big')
        return bytes(out), lines


def build():
    a = Asm()
    cdl = lambda off: (a.push(off), a.op('CALLDATALOAD'))
    mstore = lambda off: (a.push(off), a.op('MSTORE'))
    mask = lambda: (a.push(NM), a.op('AND'))

    def hash0(size):
        a.push(size)
        a.push(0)
        a.op('KECCAK256')
        mask()

    def node(sib_off):
        """[.. w n] -> [.. w]; writes (left, right) to mem[64..128); bit 0 of w selects the order."""
        cdl(sib_off)                      # w n s
        a.op('DUP2', 'DUP2', 'XOR')       # w n s d
        a.op('DUP4')
        a.push(1)
        a.op('AND')
        a.push(0)
        a.op('SUB')                       # n s d m   (m = 0 - bit: all-ones iff the bit is set)
        a.op('AND')                       # n s w
        a.op('SWAP1', 'DUP2', 'XOR')      # n w right
        mstore(96)
        a.op('XOR')                       # left
        mstore(64)

    # --- entry: one combined revert condition -------------------------------------------------
    a.note('revert unless calldatasize >= %d, selector == 0x%08x and leafIdx < 256' % (CD_END, SELECTOR))
    a.push(CD_END)
    a.op('CALLDATASIZE', 'LT')
    a.push(SELECTOR)
    a.push(0)
    a.op('CALLDATALOAD')
    a.push(224)
    a.op('SHR', 'XOR', 'OR')
    a.push(255)
    cdl(CD_LEAF)
    a.op('GT', 'OR')
    a.label_ref('fail')
    a.op('JUMPI')

    cdl(CD_MD)
    cdl(CD_SEED)
    a.op('DUP1')
    mstore(0)
    mstore(R)
    a.push(adrs(FORS_ROOTS, 0, 0, 0))
    mstore(R + 32)

    # --- FORS ---------------------------------------------------------------------------------
    for i in range(K):
        a.note('FORS tree %d' % i)
        if i + 1 < K:
            a.op('DUP1')                  # md stays at the bottom of the stack until the last tree
        if i:
            a.push(A * i)
            a.op('SHR')
        a.push((1 << A) - 1)
        a.op('AND')                       # v
        a.op('DUP1')
        a.push(adrs(FORS_TREE, i, 0, 0))
        a.op('OR')
        mstore(32)
        cdl(CD_FORS + 32 * (A + 1) * i)
        mstore(64)
        hash0(96)                         # v n
        for j in range(A):
            node(CD_FORS + 32 * ((A + 1) * i + 1 + j))   # w   (w = idx >> j)
            if j + 1 < A:
                a.push(1)
                a.op('SHR', 'DUP1')       # w' w'
                a.push(adrs(FORS_TREE, i, j + 1, 0))
                a.op('OR')
            else:
                a.op('POP')               # idx >> A == 0
                a.push(adrs(FORS_TREE, i, j + 1, 0))
            mstore(32)
            hash0(128)                    # v n   (n alone after the last level)
        mstore(R + 64 + 32 * i)
    a.note('forsPk')
    a.push(64 + 32 * K)
    a.push(R)
    a.op('KECCAK256')
    mask()                                # fp

    # --- WOTS ---------------------------------------------------------------------------------
    cdl(CD_LEAF)
    a.push(128)
    a.op('SHL')                           # fp LL   (LL = leafIdx << 128)
    a.op('DUP1')
    a.push(adrs(WOTS_PK, 0, 0, 0))
    a.op('OR')
    mstore(R + 32)
    mstore(32)                            # adrs(WOTS_HASH, leafIdx, 0, 0); fp
    for i in range(L):
        a.note('WOTS chain %d' % i)
        if i:
            a.push(i)
            a.push(55)
            a.op('MSTORE8')
        a.op('DUP1')
        a.push(254 - 2 * i)
        a.op('SHR')
        a.push(W - 1)
        a.op('AND')                       # fp dg   (dg = digit i of forsPk)
        cdl(CD_WOTS + 32 * i)             # fp dg y
        for t in range(W - 1):
            if i or t:
                a.push(t)
                a.push(63)
                a.op('MSTORE8')
            a.op('DUP1')
            mstore(64)
            hash0(96)                     # dg y next
            a.op('DUP2', 'XOR')           # dg y d
            if t == 0:
                a.op('DUP3', 'ISZERO')
                a.push(0)
                a.op('SUB')
            elif t == 1:
                a.op('DUP3')
                a.push(1)
                a.op('SHR', 'ISZERO')
                a.push(0)
                a.op('SUB')
            else:
                a.push(3)
                a.op('DUP4', 'LT')
                a.push(0)
                a.op('SUB')                   # dg y d m   (m = 0 - (t + W - dg) / W: all-ones iff t >= dg)
            a.op('AND', 'XOR')            # dg y'
        mstore(R + 64 + 32 * i)
        a.op('POP')                # fp
    a.note('WOTS public key -> leaf')
    a.push(64 + 32 * L)
    a.push(R)
    a.op('KECCAK256')
    mask()                                # fp n

    # --- Merkle -------------------------------------------------------------------------------
    cdl(CD_LEAF)
    a.op('SWAP1')                         # fp Lf n
    for j in range(H):
        a.note('Merkle level %d' % j)
        node(CD_AUTH + 32 * j)            # fp w   (w = leafIdx >> j)
        a.push(1)
        a.op('SHR')
        if j + 1 < H:
            a.op('DUP1')
        a.push(64)
        a.op('SHL')
        a.push(adrs(TREE, j + 1, 0, 0))
        a.op('OR')
        mstore(32)
        hash0(128)                        # fp Lf n   (fp n after the last level)

    # --- top hash -----------------------------------------------------------------------------
    mstore(64)
    mstore(96)
    a.push(adrs(ROOT, 0, 0, 0))
    mstore(32)
    hash0(128)
    cdl(CD_PKROOT)
    a.op('EQ')
    a.push(0)
    a.op('MSTORE')
    a.push(32)
    a.push(0)
    a.op('RETURN')
    a.label('fail')
    a.push(0)
    a.push(0)
    a.op('REVERT')
    return a.assemble()


def main():
    code, lines = build()
    artifact = {'format': 'evm-equivalence-v1', 'target': 'sphincs-fors-wots-evm', 'bytecode': '0x' + code.hex(),
                'source': open(__file__, encoding='utf-8').read()}
    with open(sys.argv[1], 'w', encoding='utf-8') as f:
        json.dump(artifact, f, indent=2)
        f.write('\n')
    if len(sys.argv) > 2:
        with open(sys.argv[2], 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')
    print('code bytes', len(code))


if __name__ == '__main__':
    main()
