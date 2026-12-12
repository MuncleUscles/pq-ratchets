<!-- SPDX-License-Identifier: CC0-1.0 OR MIT OR Apache-2.0 -->

# Why a fixed-sum WOTS+C chain costs 24 steps but a four-way EVM dispatch cannot receive a gas verdict

The enrolled leanSPHINCS leaf computes sixteen base-four digits and returns both an 18-byte leaf and a validity flag. Skipping the unused prefix of each chain looks like an inexpensive replacement for evaluating all three steps. The experiment below tests that idea against both the leaf implementation and the track's proof rules. For the bytecode given here, a valid fixed sum costs 3,406 Prague frame gas. The pinned checker stops at the first computed jump, before issuing an equivalence or worst-case gas verdict.

## The gas quantity depends on the ABI

Let `d_i` be the two-bit digit at position `i` and `S = sum(d_i)`. At step `s`, the reference replaces the current chain value by its truncated hash exactly when `s >= d_i`. All earlier steps leave that value unchanged. Starting at `s = d_i` therefore visits the same sequence of retained hash inputs. The suffix walk evaluates `48 - S` chain hashes. A true validity flag requires `S = 24`, giving exactly 24 chain hashes and two additional hashes for the digit encoding and final leaf.

The ABI also returns a leaf on canonical inputs whose digit sum differs from 24. They count as successful EVM calls. This gives a concrete counterexample to treating the fixed-sum gas figure as the successful-call worst case. Valid corpus input 7 (zero-based) has sum 18. It returns its correct leaf with the flag false and uses 3,820 gas, 414 more than a sum-24 call. The component measurements are for the standalone benchmark with zero call value. They exclude transaction intrinsic calldata gas and deployment costs.

## A suffix walk with an exactly countable cost

The generator places four consecutive entry labels at `base + 13*d_i` for each chain. The first three labels enter successively shorter suffixes. The last label stores the current value as the chain end. Each executed step stores the current value, sets the step byte in ADRS and hashes the first 68 bytes of scratch memory. Only the leading 18 bytes of the previous hash enter the next preimage. Overlapping writes into the 338-byte leaf buffer likewise retain only those 18 bytes per chain.

Each taken step costs 69 gas after initialization. Its instructions are JUMPDEST (1), PUSH1 and MSTORE (6), two PUSH1s and MSTORE8 (9), PUSH1 and PUSH0 (5), and KECCAK256 on three words (48). PUSH1 encodes even the zero step in exactly two bytes. The scratch and leaf-buffer memory expansion is independent of the digits, since the fixed writes initialize the scratch and all sixteen ends are written. After subtracting the variable executed steps, the fixed cost is 1,750 gas. Thus the bytecode's successful path costs `1750 + 69*(48-S) = 5062-69*S`. This gives an upper bound of 5,062. We did not find an all-zero-digit digest and do not claim to witness that endpoint or to lower the on-chain frontier.

| Pinned valid-vector index | Digit sum | Returned flag | revm frame gas |
| --- | ---: | --- | ---: |
| 0 through 4 | 24 | true | 3,406 |
| 5 and 8 | 21 | false | 3,613 |
| 6 | 25 | false | 3,337 |
| 7 | 18 | false | 3,820 |
| 9 | 26 | false | 3,268 |

## Why the pinned checker stops

A two-bit digit yields four legal JUMPDESTs. The `JUMP` handler in the pinned symbolic EVM asks `concretize` to establish that the destination is single-valued under the current path constraints. Canonical input validation does not fix the encoding hash's high two bits. The concrete runtime is 1,427 bytes and rebuilds byte for byte with the pinned solc, but the released checker returns `Unresolved symbolic jump target (not provably single-valued on its path)`. Changing only the ABI gas analysis cannot resolve this proof obligation. Conversely, resolving jump targets alone would still leave the all-successful-input gas obligation. PR 113 and PR 168 take a different route using a straight-line chain walk. No checker change or new ratchet record is claimed here.

## Reproduction

Use the public verifier checkout at commit `b27b6f5b323fed09eb0d36649801bf469c33fced`, Python 3.12, its pinned solver and Foundry dependencies, and solc 0.8.37+commit.f401782d. Set `PYTHONPATH` to that checkout and `RATCHET_SOLC` to the solc executable. Save the Python block as `check_suffix.py` and run `python3 check_suffix.py`. It compares all 25 pinned cases and 128 deterministic additional calls with the compiled reference. It also compares all 140 successful calls with the standalone Python leaf oracle and checks the gas formula. It replays all ten pinned valid vectors on local revm. The runtime SHA-256 is `8074174352537091b2508d3c3303f70b02c47755b06dbcba59fbcb975b46e7fa`.

Then run `python3 -m ratchet.run evm-equivalence-v1 suffix-dispatch-artifact.json` to reproduce the rejected proof. The published evidence is this negative result, its explicit witness and the associated cost accounting.

## Sources

The benchmark ABI and reference are in [Reference.sol](https://github.com/MuncleUscles/pq-ratchets/blob/fe3dc1c46f3c303324bd593cf6eb173ea30008c1/baselines/leansphincs-144bit-wotsc-leaf-evm/Reference.sol). The underlying leaf is specified by [leanVM](https://github.com/leanEthereum/leanVM/blob/b813e6792f81be77b6b6bef8baae539a0426fe48/formal/Statement/LeanSphincs.lean). Prior chain implementations measured [6,532 gas in PR 113](https://github.com/MuncleUscles/pq-ratchets/pull/113) and reported [5,663 gas in PR 168](https://github.com/MuncleUscles/pq-ratchets/pull/168). The reproduction uses the target's own oracle and test vectors. The EVM emitter and seeded test inputs below were written for this note.


```python
# SPDX-License-Identifier: CC0-1.0 OR MIT OR Apache-2.0
import hashlib
import json
import sys
from pathlib import Path
from ratchet import evm_miter as E, keccak_ref
from ratchet.evm_gas import Anvil
from ratchet.corpus_epoch3 import sphincs_144bit_wotsc_leaf

TARGET = 'leansphincs-144bit-wotsc-leaf-evm'
MASK = (2**144-1) << 112
def build():
 b=bytearray(); fix=[];labels={}
 def op(*args): b.extend(args)
 def push(v,n=None):
  n=(v.bit_length()+7)//8 if n is None else n;op(95+n);b.extend(v.to_bytes(n,'big'))
 def ptr(s):op(0x61);fix.append((len(b),s));op(0,0)
 def dest(s):labels[s]=len(b);op(0x5b)
 def load(off):push(off);op(0x35)
 def store(off):push(off);op(0x52)
 def hash_(off,size):push(size);push(off);op(0x20)
 # One guard for shape, selector, restricted ADRS fields and right padding.
 push(644);op(0x36,0x10);load(0);push(224);op(0x1c);push(0x1b2cacbb);op(0x18,0x17)
 load(36);push(0xffffffff00000000ffffffffffffffff);op(0x16,0x17)
 load(100);push(32);op(0x1c,0x17)
 load(4)
 for off in [68,*range(132,644,32)]:load(off);op(0x17)
 push(144);op(0x1b,0x17);ptr('fail');op(0x57)
 load(4);store(0)
 load(36);
 op(0x80);push(7<<96);op(0x17);store(18)
 load(68);store(50);load(100);push(224);op(0x1b);store(68)
 hash_(0,72);op(0x90);store(18);load(4);store(96);load(36);push(1<<96);op(0x17);store(114);push(0)  # encoding, digit sum
 for i in range(16):
  push(i);push(45);op(0x53)
  op(0x81);push(254-2*i);op(0x1c);push(3);op(0x16)
  op(0x80,0x91,0x01,0x90) # encoding,sum+d,d
  load(132+32*i);op(0x90);push(13);op(0x02);ptr((i,0));op(0x01,0x56)
  for step in range(3):
   dest((i,step));store(50);push(step,1);push(49);op(0x53);hash_(0,68)
  dest((i,3));store(146+18*i)
  assert all(labels[i,j]==labels[i,0]+13*j for j in range(4))
 push(24);op(0x14);store(32);hash_(96,338);push(MASK);op(0x16);store(0)
 push(64);push(0);op(0xf3);dest('fail');push(0);push(0);op(0xfd)
 for p,key in fix:b[p:p+2]=labels[key].to_bytes(2,'big')
 return bytes(b)
def data(k):
 def h(s):return hashlib.sha256(b'ethpq-wots-suffix-v1/'+str(k).encode()+s).digest()
 pad=lambda x:x[:18]+bytes(14);seed=pad(h(b's'));msg=pad(h(b'm'));adrs=0;ctr=k
 chains=[pad(h(bytes([i]))) for i in range(16)]
 cd=bytes.fromhex('1b2cacbb')+seed+adrs.to_bytes(32,'big')+msg+ctr.to_bytes(32,'big')+b''.join(chains)
 return cd
def digit(cd):
 enc=keccak_ref.keccak256(cd[4:22]+(int.from_bytes(cd[36:68],'big')|(7<<96)).to_bytes(32,'big')+cd[68:86]+cd[128:132])
 top=int.from_bytes(enc[:4],'big')
 return sum((top>>(2*i))&3 for i in range(16))
def oracle(cd):
 o,b=sphincs_144bit_wotsc_leaf(cd[4:36],int.from_bytes(cd[36:68],'big'),cd[68:100],int.from_bytes(cd[100:132],'big'),[cd[132+32*i:164+32*i] for i in range(16)])
 return o+int(b).to_bytes(32,'big')
def run():
 c=build()
 source='// SPDX-License-Identifier: MIT\nobject "WotsSuffix" { code { verbatim_0i_0o(hex"'+c.hex()+'") } }'
 compiler=dict(language='Yul',via_ir=False,optimize=False,optimize_runs=200)
 assert E.compile_source(source,compiler)==c
 art=dict(format='evm-equivalence-v1',target=TARGET,bytecode='0x'+c.hex(),source=source,compiler=compiler)
 Path('suffix-dispatch-artifact.json').write_text(json.dumps(art)+'\n')
 t=E.load_target(TARGET)
 vectors=t['valid']+t['behavior']+[data(i) for i in range(128)]
 oks=0
 for cd in vectors:
  r=E.S.run_concrete(c,cd)
  ref=E.S.run_concrete(t['reference'],cd)
  assert r[0]==ref[0] and (not r[0] or r[1]==ref[1])
  if r[0]:
   assert r[1]==oracle(cd) and r[2]==5062-69*digit(cd)
   oks+=1
 print(len(c),hashlib.sha256(c).hexdigest(),len(vectors),oks)
 with Anvil() as revm:
  for cd in t['valid']:
   ok,out,gas=revm.measure(c,cd)
   assert ok and out==oracle(cd) and gas==5062-69*digit(cd)
   print(digit(cd),gas)

if __name__=='__main__':run()
```
