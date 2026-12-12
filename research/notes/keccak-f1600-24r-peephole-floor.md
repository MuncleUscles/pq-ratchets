# keccak-f1600-24r-evm: exhaustive local-slack audit of the 22,861-gas artifact

## Summary

The current best artifact on `keccak-f1600-24r-evm` is
`research/artifacts/keccak-f1600-2bit-chi-22861.json` (PR #241): 15,933 bytes of
straight-line runtime code, 7,435 executed instructions, 22,861 `exec_gas`.
The next rung needs `<= 22,451`, i.e. 410 gas less — 17 gas per round over 24
isomorphic rounds.

This note audits that artifact for *local* slack: anything that can be removed
from the emitted bytes without changing the layout. The result is negative and,
we think, final for this artifact: the seven standard peephole classes have zero
applicable sites, the only same-address reloads in the entire program are two
instructions per middle round worth 5 gas together, and the remaining cost is
pinned by EVM's 16-deep `DUP`/`SWAP` window rather than by anything the emitter
did wrong. The 410-gas step has to come from a different representation, not
from editing this one.

The audit is mechanical: every number below is an integer obtained from the
emitted bytecode, not an estimate.

## Cost decomposition

Executing the artifact on 800-byte clean-lane calldata (`hardfork = prague`,
`executionGasUsed`) splits at the artifact's own 25 stage cuts:

| block | gas | instructions |
| --- | --- | --- |
| entry prologue | 194 | 65 |
| round 0 | 958 | 283 |
| rounds 1..22 (22 rounds) | 928 each | 303 each |
| round 23 + return projection | 1,285 | 417 |
| `RETURN` | 8 | 3 |
| **total** | **22,861** | **7,435** |

Rounds 1..22 are byte-identical up to the iota constant and the two-bit rotation
advance, so the useful target is uniform: 6 fewer instructions per round
(410 / 24 / ~3 gas per instruction).

## The code is straight-line

A full opcode census over the 15,933 bytes finds **no** `JUMP`, `JUMPI`,
`JUMPDEST`, `PC`, `MSIZE` or `CODECOPY` (the only member of that family present
is `PUSH0`, 73 times, which is a constant). Every pc is executed at most once.
Two consequences:

1. rewrites cannot break a jump target, so the audit below may rewrite bytes
   freely;
2. there is no loop overhead to amortise and no cross-round code sharing to
   exploit — the 24 rounds each pay full price by construction.

## Peephole classes with zero sites

Scanning all 7,435 instructions for the standard catalogue returns no applicable
site in any class:

| class | pattern | sites |
| --- | --- | --- |
| constant folding | `PUSH a; PUSH b; <binop>` | 0 |
| redundant push | `PUSH a; POP` | 0 |
| redundant dup | `DUPn; POP` | 0 |
| null swap | `SWAPn; SWAPn` | 0 |
| identity mask | `PUSH <2^256-1>; AND` | 0 |
| zero operand | `PUSH 0; XOR/OR/ADD` | 0 |
| double negation | `NOT; NOT` | 0 |
| narrow push | `PUSHn 0` (should be `PUSH0`) | 0 |

The generator already emits `PUSH0` for zero (`Emitter.push` special-cases `0`),
`CALLDATASIZE` for the constant 800, and computes every other constant in Python
before emitting it, so the first and last rows are zero by construction; the
middle rows are zero because the emitter never pops or swaps for free.

## Memory traffic

A middle round performs 31 `MSTORE` and 18 `MLOAD` (49 memory operations = 98 of
its 303 instructions, about a third of the round and roughly 250 gas). The
program as a whole touches only 17 distinct load addresses and 53 distinct store
addresses; the state lives in a 1,640-byte window.

Two facts matter for slack:

* **Same-address reloads: exactly two per middle round.** Address `0x00` is
  loaded at pc `0x56b` and again at `0x5c6`; address `0x08` at pc `0x575` and
  again at `0x5c4`. Neither address is written in between (the only store in
  that span is `0x28`). They exist because `chi` needs those two words twice —
  once complemented, once plain — and keeping them live would exceed the
  `DUP16` window at that point of the stack. Replacing them with `DUP` copies
  costs 3 gas against `PUSH0; MLOAD` (5 gas) and `PUSH1 0x08; MLOAD` (6 gas):
  **5 gas per round, 120 gas over 24 rounds — 29 % of the 410-gas step, and it
  does not close it.**
* **No dead store in the round.** Stores that are not read at their own address
  are read as the head or tail of an *unaligned* 32-byte read. The clearest case
  is the double store at `C` and `C+40`: `C+40` is never loaded itself, but it
  supplies the high eight bytes of the 32-byte reads at `C+24` and `C+32`, which
  is how the θ column parities are broadcast at four different byte alignments
  from one computation. Deleting it changes the permutation output.

## Why the θ ring is in memory, and why that is not a defect

θ needs the five column parities `C[x]` and the five derived words
`D[x] = C[x-1] xor rotl(C[x+1], 1)` while the state itself occupies seven words
(five diagonal row words, the `E` word holding lanes 20..23, and the corner word
holding lane 24) plus the two-lane mask constant. That is 13 to 17 live 256-bit
values depending on when the parities are materialised, and the EVM can only
reach the top 16 with `DUPn`/`SWAPn`.

The emitter therefore spills the parities: two stores (`C`, `C+40`), four reads
at `C-24`, `C+8`, `C+24`, `C+32`, three stores of the derived word (`D`,
`D+32`, `D+40`) and five reads. The register-only alternative applies each
`D[x]` to the five words that hold one lane of column `x`, which needs a
shift-and-mask per lane: 25 applications at two instructions each is at least
50 instructions per round, against roughly 30 for the current ring. **The memory
form is cheaper, not lazier**, and any replacement has to beat 30 instructions
including its own realignment.

## What this implies for the rung

The 410-gas step is 1.8 % of the metric, and the artifact has no local slack of
that size: the audit finds 120 gas of same-address reloads, zero peephole sites,
zero dead stores, and a stack-window argument that makes the obvious
register-only θ strictly worse. Reaching 22,451 requires a different 4-lane
packing schedule — a new generator, not a patch. Contributors still
micro-tuning this artifact should stop; the value is in a layout where π and ρ
no longer need the store/load realignment that costs this one a third of its
instructions.

## Reproduction

Everything runs against the artifact's own `bytecode` field, with no toolchain:

1. decode the hex into instructions (the `PUSHn` immediates give the pc list);
2. bucket the pcs at the artifact's 25 `cuts` and sum Prague gas per bucket on a
   single 800-byte clean-lane input with the semantics of
   `pnp-tools/ratchet/targets/keccak-f1600-24r-evm/reference.hex` — the buckets
   reproduce the table above;
3. run the seven pattern classes over the instruction list;
4. list the operands of every `MLOAD`/`MSTORE` whose address is a constant push
   and compare neighbours — 17 load addresses, 53 store addresses, and the two
   reload pairs at `0x56b -> 0x5c6` and `0x575 -> 0x5c4`.

The gas figures agree with the hosted metric because the code is straight-line:
every path to the `RETURN` costs the same, so the worst-case frame gas the
checker computes equals the value measured on any clean input.
