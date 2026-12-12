# Shift-telescoped residue tables: mod-q constants decoded with one SHR, no mask, no MOD

**Track:** pq-ratchets (applies to every MULMOD/ADDMOD/MOD-based kernel under a `max_codesize` cap; worked example: `ethfalcon-nttinv512-evm`, q = 12289).

## 1. Problem

Code-capped NTT targets (for example `ethfalcon-nttinv512-evm`, 2,378 B; `ethfalcon-nttfw512-evm`, 2,145 B) carry hundreds of twiddle constants. The common encodings each have a cost:

- **One `PUSH2` per constant.** 3 bytes per constant, so 1,533 B for the 511 inverse twiddles. That is 64% of the inverse cap before any code.
- **Packed 16-bit fields.** About 2 bytes per constant, but every read needs `SHR` plus `AND 0xffff` (or `0x3fff`), which is about 12 gas and 3 to 4 extra code bytes per use site.
- **CRT literals** (see prior art). A field residue is recovered as `W mod p_j` for distinct moduli p_j, which costs one `MOD` per decode.

Most of these constants are consumed only by `MULMOD(x, c, q)` (or `ADDMOD`/`MOD` with modulus q). Such a consumer only needs an operand **congruent** to c mod q, not c itself. Every MULMOD operand is reduced inside the opcode, and EVM `MULMOD` is exact for full 256-bit operands.

## 2. Construction and lemma

Fix a modulus q, a stride s with 2^s > q - 1, and constants c_0, ..., c_(k-1). Define digits t_i for i = k-1 down to 0 by

    H_k = 0;   t_i = (c_i - 2^s * H_(i+1)) mod q  in [0, q);   H_i = t_i + 2^s * H_(i+1),

and set W = H_0 = sum_i t_i * 2^(s*i).

**Lemma.** For every i, `W >> (s*i)` equals H_i, and H_i ≡ c_i (mod q). Also W < 2^(s*k).

*Proof.* Each digit satisfies t_i < q <= 2^s, so the digits do not overlap. `W >> (s*i)` therefore drops exactly t_0..t_(i-1), leaving sum_(j>=i) t_j * 2^(s*(j-i)) = H_i. By construction H_i = t_i + 2^s * H_(i+1) ≡ (c_i - 2^s * H_(i+1)) + 2^s * H_(i+1) = c_i (mod q). The bound W < 2^(s*k) follows from t_i < 2^s. ∎

**Consequence.** With s = 14 and q = 12289, one `PUSH32` holds k = 18 constants, about 14 bits each; the information content is log2 q ≈ 13.58 bits. Constant i is fed to `MULMOD(x, ·, q)` as `SHR(14*i, W)` (slot 0 is `W` itself), with no `AND` and no `MOD`. In a loop where W is stack-resident, a use costs `DUP` + `PUSH1` + `SHR` = 9 gas and 5 code bytes. That replaces `SHR` + `AND` decoding (about 15 gas) or a per-iteration `PUSH2` block (3 B per constant).

## 3. Worked numbers: ETHFALCON-512 inverse table

- All 511 inverse twiddles (`psirev` table of the pinned `ethfalcon-nttinv512-evm` Reference.sol on `main`, entries 1..511) fit in **29 `PUSH32` words, 935 code bytes**, against 1,533 B as `PUSH2` immediates. That saves 598 B, about 25% of the 2,378 B cap.
- The same table packed as 16-bit fields would need a mask on every read. The telescoped form needs none.
- `residue_table.py` (Appendix A) builds the 29 words from the pinned `Reference.sol`, checks the lemma for all 511 entries, and checks 2,000 random tables over q ∈ {12289, 8380417, 3329, 7681, 65537} with random strides.
- `evm_demo.py` (Appendix B) emits a runtime per word that computes `MULMOD(x, SHR(14*i, W), 12289)` for every slot. On anvil (Prague) **145/145 calls** (29 words × 5 inputs x ∈ {0, 1, q-1, random 64-bit, 2^256-1}) match x·c_i mod q.

## 4. Use in a full kernel

I used a stride-16, three-slot variant inside a complete 4-lane inverse NTT for `ethfalcon-nttinv512-evm`. It is not submitted as a rung, because it does not clear the min-step; its numbers are in §6. Each quad of 4 coefficients needs the twiddles z1, z3 = z1² and z1·z3 for its three MULMOD lane reductions. These ride in one `PUSH6` V with z1 = V, z3 ≡ V>>16 and z1·z3 ≡ V>>32. That gives 7 bytes per quad instead of 9, and 4 stack slots per calldata word instead of 12. Freeing those slots let the first radix-4 tile run on the stack inside the ingest loop. The kernel matches the reference on random, all-zero and all-(q-1) inputs and reverts on out-of-range input. Source: branch `falcon-inv-4lane-wip` of AnsWaqar/pq-ratchets.

## 5. When it does not apply

The decoded operand is congruent to c but much larger than c. It must never feed a plain `MUL`, `ADD` or SWAR lane arithmetic, where the exact small value is required. In SWAR radix-4 tiles the multipliers enter `MUL` on packed lanes, so those constants still need exact encodings. The trick is for constants consumed modulo q only.

## 6. Limitations

- Each decode costs about 6 more gas than a stack-resident `PUSH2` copy. The trade pays off only where code bytes bind, that is under `max_codesize`.
- I have not produced a credited rung using it. My 4-lane inverse kernel measures 75,737 gas at 3,273 B (over the cap). That is above the 65,451 needed to step the 71,351 frontier.
- The prior-art search was limited to this repository's research branch and ledger.

## Reproduce

```sh
python3 residue_table.py baselines/ethfalcon-nttinv512-evm/Reference.sol      # 29 words / 935 B, 2000/2000 random tables
anvil --hardfork prague &  python3 evm_demo.py baselines/ethfalcon-nttinv512-evm/Reference.sol   # 145/145
```

## Appendix A: residue_table.py

```python
#!/usr/bin/env python3
"""Shift-telescoped residue tables.
Given constants c_0..c_{k-1} mod q and a stride s with 2^s > q-1, build an integer W < 2^(s*k) with
    (W >> (s*i)) % q == c_i % q   for every i,
so each constant is available to MULMOD/ADDMOD/MOD as the operand  W >> (s*i)  (no AND mask, no MOD decode).
Usage: python3 residue_table.py   (self-test on the full ETHFALCON-512 inverse twiddle table)"""
import sys, hashlib, re

def build(consts, q, s):
    assert (1 << s) > q - 1
    k = len(consts); t = [0]*k
    hi = 0                                   # value of W >> (s*(i+1))
    for i in range(k-1, -1, -1):
        t[i] = (consts[i] - (hi << s)) % q   # 0 <= t_i < q < 2^s
        hi = t[i] + (hi << s)
    W = hi
    assert W < (1 << (s*k))
    return W

def check(W, consts, q, s):
    return all((W >> (s*i)) % q == c % q for i, c in enumerate(consts))

def inv_table(path):
    src = open(path).read()
    blk = re.findall(r'uint256\[32\] memory psirev = \[(.*?)\];', src, re.S)[-1]
    ws = [int(x.replace('uint256(', '').replace(')', ''), 16) for x in re.findall(r'(?:uint256\()?0x[0-9a-fA-F]+\)?', blk)]
    return [(ws[k >> 4] >> (16*(k & 15))) & 0xffff for k in range(512)]

if __name__ == '__main__':
    Q = 12289
    ref = sys.argv[1] if len(sys.argv) > 1 else 'baselines/ethfalcon-nttinv512-evm/Reference.sol'
    INV = inv_table(ref)
    tab = INV[1:]                                  # 511 inverse twiddles
    s, per = 14, 18                                # 18 x 14 = 252 bits per PUSH32 word
    words = [build(tab[j:j+per], Q, s) for j in range(0, len(tab), per)]
    assert all(check(w, tab[j*per:(j+1)*per], Q, s) for j, w in enumerate(words))
    assert all(w < (1 << 256) for w in words)
    print('ETHFALCON-512 inverse twiddles (511): %d PUSH32 words = %d code bytes (vs %d as PUSH2)' %
          (len(words), sum(1 + (w.bit_length()+7)//8 for w in words), 3*len(tab)))
    import random
    random.seed(1)
    for trial in range(2000):                      # randomized self-test of the construction
        q = random.choice([12289, 8380417, 3329, 7681, 65537])
        s = q.bit_length() + random.randint(0, 3); k = random.randint(1, 256 // s)
        cs = [random.randrange(q) for _ in range(k)]
        assert check(build(cs, q, s), cs, q, s)
    print('randomized self-test: 2000/2000 tables verified')
```

## Appendix B: evm_demo.py

```python
#!/usr/bin/env python3
"""Replays the residue-table decode on a real EVM (anvil, Prague): for every table word W and slot i,
the runtime computes MULMOD(x, SHR(14*i, W), q) with no mask and no MOD, and the result is compared with x*c_i mod q."""
import json, sys, random, urllib.request
sys.path.insert(0, '.')
from residue_table import build, inv_table
Q = 12289; S = 14; PER = 18
INV = inv_table(sys.argv[1]); tab = INV[1:]
A = '0x00000000000000000000000000000000000000ee'
def rpc(m, p):
    r = urllib.request.Request('http://127.0.0.1:8545', json.dumps({'jsonrpc':'2.0','id':1,'method':m,'params':p}).encode(), {'content-type':'application/json'})
    return json.load(urllib.request.urlopen(r, timeout=60))
def runtime(W, k):
    c = bytes([0x7f]) + W.to_bytes(32, 'big')           # PUSH32 W
    for i in range(k):
        c += bytes([0x61]) + Q.to_bytes(2, 'big')         # PUSH2 q
        c += bytes([0x81])                                 # DUP2 (W)
        if i: c += bytes([0x60, S*i, 0x1c])                # PUSH1 14i, SHR
        c += bytes([0x5f, 0x35, 0x09])                     # PUSH0 CALLDATALOAD (x), MULMOD
        c += bytes([0x61]) + (32*i).to_bytes(2,'big') + bytes([0x52])  # PUSH2 32i, MSTORE
    c += bytes([0x61]) + (32*k).to_bytes(2,'big') + bytes([0x5f, 0xf3])  # RETURN(0, 32k)
    return '0x' + c.hex()
random.seed(3); ok = 0; tot = 0
for j in range(0, len(tab), PER):
    cs = tab[j:j+PER]; W = build(cs, Q, S); code = runtime(W, len(cs))
    for x in (0, 1, Q-1, random.randrange(1 << 64), (1 << 256) - 1):
        r = rpc('eth_call', [{'to': A, 'data': '0x' + x.to_bytes(32, 'big').hex()}, 'latest', {A: {'code': code}}])['result']
        got = [int(r[2+64*i:2+64*(i+1)], 16) for i in range(len(cs))]
        exp = [x*c % Q for c in cs]
        tot += 1; ok += (got == exp)
print(f'EVM replay: {ok}/{tot} calls match x*c_i mod q for all {len(tab)} inverse twiddles')
```
