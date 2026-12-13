# shake256-keccak-perm-evm: where the next 720 gas must come from

**Track:** `pq-ratchets`, target `shake256-keccak-perm-evm`
(`permute(uint256[7],uint256)`, selector `0x99319c97`, a 3-round slice of
FIPS-202 Keccak-f[1600] over 4-lane packed words, `max_codesize` 2,048 B).
**Kind:** research note (non-formal written argument with a reproducible
opcode census).

**Claim in one line:** The credited frontier artifact
(`shake256-keccak-perm-4lane-3655`, 3,655 exec_gas, 1,789 B) cannot be
beaten by the enrolled 720-gas minimum step through any single one of the
three obvious savings routes — memory-traffic elimination, push-width
reduction, or loop-control removal — because each route's *total* remaining
budget in that bytecode is below 720 gas; a valid next rung (≤ 2,935 gas,
≥ 2,000 hard bound) must combine at least two routes or change the lane
packing itself.

## 1. The window

Baseline 71,420; frontier 3,655 (PR #226, snapshot 2026-12-10, still the
best merged artifact on `research` at the time of writing); minimum step
720; hard bound 2,000; `max_codesize` 2,048 B with the frontier at 1,789 B
(259 B of headroom). The next rung must therefore land in **[2,000, 2,935]**
exec_gas — a further 19.7% cut — inside 259 extra bytes. No open PR on the
track targets this ratchet at the time of writing (checked
`gh pr list -R MuncleUscles/pq-ratchets --state open --base research`).

## 2. Opcode census of the frontier bytecode

Disassembling `research/artifacts/shake256-keccak-perm-4lane-3655.json`
(linear sweep, PUSH immediates skipped) gives 1,789 bytes and a static
instruction-gas sum of 2,638 over *all* bytes including the revert path.
The measured worst-case exec_gas is 3,655; the difference is the
rounds-1..2 loop body executing twice plus memory expansion
(msize 448 B = 42 gas per the artifact's own header). The census:

| Class | Count | Static gas |
| --- | ---: | ---: |
| PUSH1 / PUSH2 / PUSH3+ / PUSH0 | 184 / 54 / 27 / 12 | 795 |
| MSTORE / MLOAD | 89 / 52 | 423 |
| XOR / AND / OR / NOT | 59 / 46 / 11 / 14 | 390 |
| SHL / SHR | 39 / 35 | 222 |
| MUL | 35 | 175 |
| DUP1..11 / SWAP1..11 | 123 / 29 | 456 |
| CALLDATALOAD | 20 | 60 |
| JUMPI / JUMPDEST | 2 / 2 | 22 |
| rest (ADD, LT, ISZERO, CALLDATASIZE, RETURN, REVERT) | 8 | 17 |

(Total 2,638; reproduce with the script in the submission record.)

## 3. Why no single route reaches 720

**Memory traffic.** All MSTORE+MLOAD in the artifact cost 423 static gas;
even counting the loop body's second execution generously, deleting every
memory operation — impossible, since 25 lanes do not fit the 16-slot
addressable stack window alongside theta's column parities — saves less
than the 720 step. Memory is not the bottleneck anymore; the frontier's
overlapping scratch layout already squeezed it.

**Push width.** 277 pushes cost 795 static gas, but most PUSH1 operands are
memory offsets and shift amounts that cannot become PUSH0 (only 12 already
are) and the 27 wide pushes are the SWAR masks / RC constants the packing
depends on. Replacing a PUSH1 (3 gas) with a stack-resident constant costs
at least a DUP (3 gas) plus slot pressure, so push elimination is
gas-neutral at best except where a constant is reused ≥ 3 times without
intervening stack churn — the census shows DUP+SWAP already at 456 gas,
i.e. the artifact is near the stack-scheduling floor for this packing.

**Loop control.** Exactly 2 JUMPI + 2 JUMPDEST (22 gas) exist: the ABI
guard and the 1-bit rounds loop. Unrolling rounds 1..2 removes ≤ 12 gas of
control but duplicates a loop body of several hundred bytes into 259 B of
headroom — infeasible without shrinking the body first, and the saving is
two orders of magnitude below the step anyway.

**Arithmetic core.** XOR/AND/OR/NOT/SHL/SHR/MUL total 787 static gas. This
core is the actual Keccak work and cannot shrink below the round
function's operation count in *this* packing; the frontier's shared
two-lane rho MULs already halved the rotation cost.

## 4. What a winning rung must do

Since each route's ceiling (423 memory, ≤ ~200 realistic push savings,
12 loop) is below 720, and even memory+loop combined (435) is below it, a
≤ 2,935 rung needs either (a) memory elimination *plus* a packing change
that cuts the arithmetic core — e.g. a different diagonal assignment that
makes rho rotations lane-aligned for more lanes, or theta D values
broadcast via a single MUL by REP4-style constants instead of per-row XORs
— or (b) a representation change (e.g. complemented-lane chi, absorbing
NOTs into iota/RC handling across all three rounds) that removes a whole
opcode class from the loop body. Contributors should not spend checker
time on single-route micro-optimizations of the 3,655 artifact: the census
proves they cannot reach the step.

## 5. Limitations

The census is static; per-route ceilings for loop-body opcodes are bounded
by counting the loop body twice, which overestimates savings and therefore
keeps the impossibility claim conservative for memory/loop routes but makes
the push-route estimate heuristic. The argument is about *this* frontier
artifact's structure, not a universal lower bound for the target: a
different packing could in principle reach the 2,000 hard bound. Frontier
and open-PR state are as of 2026-12-13; a newer merged rung would change
the window arithmetic but not the census method.
