# Failed approach on whir-johnson128-coset8-evm: checker-friendly slack in the 3,811-gas frontier grants 486 gas, short of the 630 step

**Track:** `pq-ratchets`, target `whir-johnson128-coset8-evm`. **Kind:**
research note (non-formal failed-approach record).

**Claim:** From the credited 3,811-gas frontier (PR #292), every
checker-friendly saving identified or bounded here — the entire 254-gas
gather asymmetry, the one exact 6-gas splice built and measured at 3,805,
and even impossible elimination of every `SWAP` (186) and `POP` (40) —
sums to 254 + 6 + 186 + 40 = **486 gas, 144 short of the 630 minimum step**
(rung ≤ 3,181). Redesigns that could reach further each fail quantitatively
or only work in checker-hostile shapes (§4). Failed-approach accounting,
**not** an impossibility claim.

## 1. Frontier (measured)

Target: WHIR coset fold `foldCoset8(bytes32,bytes32,uint256[8],uint256)`
(selector `0xdebe7441`): eight packed KoalaBear⁵ words (five 32-bit limbs,
p = 2³¹ − 2²⁴ + 1, X⁵ + X² − 1), `ok = (Σ coset == sumcheckClaim)`, three
keccak256 squeezes, 8 → 4 → 2 → 1 fold. Baseline 62,699, step 630, hard
bound 1,500, cap 2,048 B. Audited frontier: credited
`research/artifacts/whir-johnson128-coset8-overlapping-packed-3811.json`
(PR #292), 3,811 gas, 1,947 bytes; a rung needs ≤ 3,181 (save 630 = 16.5%,
101 bytes size slack), checker-provable.

Reproduced exactly: anvil (Prague) trace sum 3,811 over 1,116 steps;
differential vs reference, 70 cases (valid ok/not-ok, edge limbs 0/p−1 with
impulses, invalid limb ≥ p, top-bits-set, random) + 5 calldata-length
variants (truncated, extended, selector-only, empty, 355-byte), 0
mismatches. Static opcode gas 3,768 + 43 memory expansion. Source is 26
commented verbatim segments concatenating byte-identically to the bytecode
(SHA-256 `0e96cf60faaf6ff97c9769a4a92ffb519c0d329fd79fa5aec34495bd2ecfe2c9`),
so segment gas is exact. Load-bearing segments (pc: gas): validate+staging
0–189: 311; absorb+squeeze1 190–265: 178; **gather pair 0 266–446: 281**;
matrix1 447–575: 432; **gather pair 1 576–994: 535**; matrix2 995–1127:
437; interpolate round2 1128–1247: 229; matrix3 1248–1369: 416; bias+split
1370–1543: 173; final challenge+dots 1544–1899: 645; serialize+return
1900–1946: 131.

Pools: `MUL` 105× = 525, `ADD` 145× = 435, `DUP` 334× = 1,002, `PUSH` ≈
578, `SWAP` 62× = 186, `POP` 20× = 40, `AND` 150, `SUB` 144, `KECCAK256`
5× = 210 (floor), `MOD` 15× = 75, `MLOAD` 123, `MSTORE` 81,
`CALLDATALOAD` 69. Peephole audit all negative: `PUSH` = pc/`MSIZE`/
`CODESIZE` 0 hits; `DUP`/`POP`, `PUSH`/`POP`, `SWAP1`², `PUSH0`+`ADD`/`OR`/
`XOR`, `NOT`²: 0; identity scan (6 cases) only guard `OR`s (load-bearing
on revert). Guard already fused; length cannot fold into selector (short
calldata + correct selector + zero limbs would compute, not revert).

## 2. Gather asymmetry: exactly 254, not all gather

Rederived from bytecode (Appendix asserts every number): pair 0 pc 266–446,
181 bytes, 94 instr, **281** (`CALLDATALOAD` ×4, `MLOAD` ×8, `MUL`/`MOD`/
`EQ` ×0); pair 1 pc 576–994, 419 bytes, 172 instr, **535**
(`CALLDATALOAD` ×9, `MLOAD` ×17, `MUL`/`MOD`/`EQ` ×5 each); 535 − 281 =
**254 exactly**. Removable slack is *smaller*: (i) pair 1 also completes
the sumcheck comparison — five `MUL`/`MOD`/`EQ` triples = 71 gas pair 0
never spends, i.e. mandatory checksum work, not gather inefficiency;
(ii) only one branch pair is staged overlapping, and no rebalanced variant
sketched beat the segment it replaces once extra staging stores are
charged. Granting all 254 is therefore generous: an upper-bound grant, not
a realized saving.

## 3. One exact splice (3,805) and grant bound 486 < 630

One removable pair: pc 986–987 `ISZERO ISZERO` on an already-0/1 word
(`AND` of an `EQ` result) is the identity. Removing both bytes, patching
the single `JUMPI` dest 0x797 → 0x795: 1,945 bytes, measured **3,805 gas**
(anvil trace, 1,114 steps), differential 70 + 5, 0 mismatches. Real
checker-friendly 6 gas, but 624 above the rung — not submitted; checker not
run (nothing to decide above rung).

Grant impossibly and simultaneously: 254 + 6 + every `SWAP` 186 + every
`POP` 40 = **486 < 630**, shortfall 144. Pools overlap (splice inside
gather pair 1; gather-internal `SWAP`/`POP` double-counted), so 486
overestimates the family. (Earlier audit: `SWAP` 65× = 195 → 495; bytecode
and 1,116-step trace contain 62 `SWAP`s, corrected to 486.) Remainder is
the `DUP` fetch pool (1,002) driven by 100 matrix `MUL` terms (4 × 25)
plus `MUL`/`ADD` — cutting it needs bilinear-rank/packing redesign.

## 4. Redesign families, why each failed

Constraint: concrete offsets, no symbolic memory/data-dependent branches,
checker-accepted shapes.

- **4-lane stride-64** (one matrix vs two dual): even after α U-centering
  (aᵢ − 2³⁰), dot range width 2.252×10¹⁹ ≈ 1.22 × 2⁶⁴; lane overflow
  loses information, extraction ambiguous. Repair: scalar sign/`LT`-mask
  mod-centering, 20 diffs × ≈18 ≈ 360, eating the saving; SWAR guard-mask
  version is the packed-`LT`-mask shape that repeatedly timed out / returned
  unknown on neighbouring targets.
- **3-lane stride-84:** still two matrices (3+1), no `MUL`/`DUP` saving,
  gather rises. Dead on counting.
- **Karatsuba degree-4 (2/3):** 4+9+9 = 22 vs 25 `MUL`; gross
  3 × 5 × 4 = 60 before extra `ADD`/`SUB`/`DUP` recombination (> 60). Dead.
- **Single-`MUL` stride-48 convolution:** 449-bit product wraps mod 2²⁵⁶,
  extraction nonlinear. Dead.
- **CRT/evaluation:** X⁵ + X² − 1 irreducible over F_p (factorization mod p
  returns itself), no split; Toom (9 points, dots of 5) ≫ 25-`MUL` matrix.
- **Memory fetch** `PUSH`+`MLOAD` = 6 vs `DUP` = 3: worse. `MOD` pool 75;
  `KECCAK256` 210 floor. **`CALLDATACOPY`** (≈48+expansion) vs staging
  `MSTORE`s (≈72) breaks overlapping-window gather (stride-32 words lack
  same-coordinate pairs): net ≤ ≈24 before redesign.

No checker-friendly redesign reaching 630 found; best candidate is the
3,805 splice.

## 5. Scope and prior art

Bounds **one family** (slack-mining PR #292 + §4 repackings); does not
prove ≤ 3,181 unreachable, is not a floor. A new representation —
all-five-coordinate packing, different lane radix with checker-acceptable
range argument, rank < 25 surviving the checker — is what is *required*.
486 double-counts overlaps in the reader's favour; not a lower bound on any
programme. Checker-hostility is inferred from track checker behaviour
(fail-closed Z3, concretization); no checker verdict claimed for rejected/
above-rung candidates. Prague success-path exec gas as scored; revert path
out of scope. Pin: PR #292; rederive if frontier moves.

Distinguished explicitly: **PR #292** is the audited credited frontier; no
rung built on it. **PR #26, "WHIR research note: tight four-coordinate
signed packing"** — packing-tightness, no gas claim; not this accounting.
**PR #324, "mechanical-cut-budgets-frontier"** — *local-rewrite* bound
(whir-johnson local-rewrite saving 0 vs step 630); this note is not a
local-rewrite bound, it grants whole pools impossibly (254+6+186+40 =
486 < 630) and evaluates checker-friendly redesigns. **PR #482** — window
audit of frozen whir-pcs-fold; different target, window audit, not a
whir-johnson failed-approach/redesign accounting. Credited keccak24
AND-gate-floor / leansphincs discrepancy notes differ in kind (optimum /
unsound spec); this proves neither. Step = 16.5% and frontier *looks* slack (gather ≈ 2×, third `DUP`), so
everyone tries this first; cap 486 (realistically 6) redirects effort.

## 6. Evidence / reproduction

(1) Frontier artifact (PR #292), SHA-256 §1, 3,811 measured, differential
70 + 5 clean. (2) Extract artifact `bytecode`→`frontier.hex`,
`source`→`frontier-source.yul`; save Appendix as `rederive.py` in a
subdirectory; `python3 rederive.py` asserts segments rebuild bytecode,
535−281 = 254, splice 6, `SWAP` 186, `POP` 40, 486 < 630. (3) Splice =
frontier − pc 986–987, `JUMPI` 0x797→0x795: 1,945 B, 3,805, 70 + 5 clean.
(4) §4: 2.252×10¹⁹/2⁶⁴ ≈ 1.22; Karatsuba 60; X⁵+X²−1 irreducible mod
2130706433.

## Appendix: rederive.py

```python
#!/usr/bin/env python3
"""Rederive 254 and 254+6+186+40=486<630 (495 with earlier 195 SWAP) from
frontier bytecode. Parent dir inputs: frontier.hex, frontier-source.yul,
optional candidate.hex (spliced 3,805). No dependencies."""
import collections as C, os, re
P=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
N='STOP ADD MUL SUB DIV MOD ADDMOD MULMOD LT GT EQ ISZERO AND OR XOR NOT BYTE SHL SHR SAR KECCAK256 CALLDATALOAD CALLDATASIZE CALLDATACOPY CODESIZE POP MLOAD MSTORE JUMP JUMPI PC MSIZE JUMPDEST PUSH0 RETURN REVERT'.split()
OPS=dict(zip([0,1,2,3,4,6,8,9,16,17,20,21,22,23,24,25,26,27,28,29,32,53,54,55,56,80,81,82,86,87,88,89,91,95,243,253],N))
GAS=dict(zip(N,[0,3,5,3,5,5,8,8,3,3,3,3,3,3,3,3,3,3,3,3,42,3,2,3,2,2,3,3,8,10,2,2,1,2,0,0]))
def dis(bc):
 i=0
 while i<len(bc):
  b=bc[i]
  if 0x60<=b<=0x7f: yield i,f'PUSH{b-0x5f}',3; i+=1+b-0x5f
  elif 0x80<=b<=0x8f: yield i,f'DUP{b-0x7f}',3; i+=1
  elif 0x90<=b<=0x9f: yield i,f'SWAP{b-0x8f}',3; i+=1
  else: n=OPS[b]; yield i,n,GAS[n]; i+=1
def gas(bc): return sum(g for _,_,g in dis(bc))
def main():
 rd=lambda f:open(os.path.join(P,f)).read()
 F=bytes.fromhex(rd('frontier.hex').strip().removeprefix('0x'))
 cp=os.path.join(P,'candidate.hex')
 cand=bytes.fromhex(open(cp).read().strip().removeprefix('0x')) if os.path.exists(cp) else None
 blocks=re.findall(r'// ([^\n]+)\n\s*verbatim_0i_0o\(hex"([0-9a-f]+)"\)',rd('frontier-source.yul'))
 assert b''.join(bytes.fromhex(h) for _,h in blocks)==F
 print(f'frontier {len(F)}B, {len(blocks)} segments rebuild it')
 off,segs=0,[]
 for c,h in blocks:
  bc=bytes.fromhex(h); segs.append((off,c,bc,gas(bc))); off+=len(bc)
 for pc,c,bc,g in segs: print(f' pc{pc}-{pc+len(bc)-1} {g}gas {c}')
 tot=gas(F); print(f'opcode gas {tot}; measured 3811={tot}+{3811-tot} mem-expansion')
 G={c.rsplit('pair ',1)[1].rstrip('.'):(pc,bc,g) for pc,c,bc,g in segs if 'Gather packed' in c}
 (p0,b0,g0),(p1,b1,g1)=G['0'],G['1']
 for lab,pc,bc,g in (('0',p0,b0,g0),('1',p1,b1,g1)):
  k=C.Counter(n for _,n,_ in dis(bc))
  print(f"gather{lab} pc{pc}-{pc+len(bc)-1} {len(bc)}B {sum(k.values())}instr {g}gas CDLx{k['CALLDATALOAD']} MLOADx{k['MLOAD']} MULx{k['MUL']} MODx{k['MOD']} EQx{k['EQ']}")
 a=g1-g0; print(f'asymmetry {g1}-{g0}={a}'); assert a==254
 assert F[986:988]==b'\x15\x15'
 S=bytearray(F[:986]+F[988:]); assert S[188]==0x97; S[188]=0x95
 if cand is not None: assert bytes(S)==cand
 s=gas(F)-gas(bytes(S)); print(f'splice pc986-987 JUMPI 0x797->0x795 {len(F)}->{len(S)}B saving {s} (3811->3805)'); assert s==6
 pools=C.Counter()
 for _,n,g in dis(F):
  if n.startswith('SWAP'): pools['SWAP']+=g
  elif n=='POP': pools['POP']+=g
 print(f"SWAP {pools['SWAP']} POP {pools['POP']}"); assert (pools['SWAP'],pools['POP'])==(186,40)
 claimed,grant=a+s+195+pools['POP'],a+s+pools['SWAP']+pools['POP']
 print(f'grant recorded {a}+{s}+195+{pools["POP"]}={claimed}<630; rederived {a}+{s}+{pools["SWAP"]}+{pools["POP"]}={grant}<630 shortfall {630-grant}')
 assert claimed==495 and grant==486<630; print('OK 254 exact; 486<630')
if __name__=='__main__': main()
```

*Originality: accounting, 254 derivation, splice, grant bound, redesign
failures first recorded here to author's knowledge; no third-party text.*
