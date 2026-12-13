# Lane-complementation polarity cannot clear the keccak-f1600-24r-evm rung: at most 1 NOT per round

Research note for `keccak-f1600-24r-evm` (pq-ratchets, Policy v8).
No gas claim, no rung requested. This note closes one specific
optimization route — storing Keccak lanes complemented ("polarity",
time-varying lane complementation) to delete the NOTs in chi — for the
current frontier schedule family, with a proof instead of a search.

## Setting

The credited frontier is 21,460 `exec_gas` (stride-two diagonals,
`research/artifacts/keccak-diagonal-walk.json`); a rung must reach
<= 21,050 (minimum step 410). Measured breakdown of the frontier
(own EVM simulator, reproduces the credited metric exactly and
matches reference Keccak-f[1600] on random lanes): entry 989 gas,
23 diagonal rounds at 872 gas, finish 333, memory expansion 82.

Each diagonal round evaluates chi, `out = a ^ (~b & c)`, word-parallel
over packed rows 3, 2, 4, 0 with row 1 in overlapping windows, using
5 NOTs per round (3 gas each). The naive polarity budget is therefore
5 x 3 x 23 = 345 gas — close to the 410 step, which makes the route
look attractive. It is not available, as shown below.

## Lemma (zero-NOT chi forms)

Store lanes with polarities `A = a^alpha`, `B = b^beta`,
`C = c^gamma` (xor with all-ones) and require output polarity `pi`.
Then chi has a two-op zero-NOT form **iff** `beta != gamma` and
`pi = alpha ^ gamma`:

- `beta=1, gamma=0`: `(B & C) ^ A` (AND form);
- `beta=0, gamma=1`: `(B | C) ^ A` (OR form).

Every other polarity choice needs a third op (a NOT, or the extra XOR
of the identity `a ^ c ^ (b & c)`), so it saves nothing against the
frontier's NOT+AND+XOR. Verified by exhaustive truth table over all
alpha/beta/gamma/pi and all a/b/c (`polarity_bound.py`, check 1).

## Theorem (odd cycle per packed row)

In one chi row, a zero-NOT evaluation of every triple needs
`beta_x != gamma_x` for all x in Z5, where `beta_x` is the polarity
of lane x+1 and `gamma_x` of lane x+2. That is alternating polarity
around a 5-cycle — impossible. Hence **every packed row word needs
its NOT (or equivalent third op), for every polarity assignment**,
whatever theta/rho/pi deliver and whatever output polarity is chosen.
(Z3: the alternating constraints are UNSAT; `polarity_bound.py`,
check 2. This part needs no model of theta at all.)

## Cycle model (Z3)

To also account for polarity propagation, we modeled the full cycle:
polarity pattern `p[x][y]` per round; theta output polarity
`q[x][y] = p[x][y] ^ colpar[x-1] ^ colpar[x+1]` with
`colpar[x] = xor_y p[x][y]`; rho/pi permutes q by
`(x,y) -> (y, 2x+3y mod 5)`; chi output polarity must equal the next
round's pattern. Minimizing NOT words (a row counts 1 unless all five
triples have a zero-NOT form) over cycle lengths 1..6:

- all 5 rows: minimum **5 NOT words/round** at every cycle length;
- the frontier's 4 packed rows (3,2,4,0): minimum **4/round**.

So against the frontier's 5 NOT/round, polarity saves **at most
1 NOT/round = 3 gas/round = 69 gas over the 23 diagonal rounds**
(plus at most 3 in entry), before any entry/finish polarity
conversion costs. That is 17% of the 410-gas minimum step. This is
consistent with the credited `keccak-11lane-timevarying-lc` artifact,
whose time-varying complementation cut NOTs only 157 -> 141 over the
whole permutation.

Per-copy complementation is worse: a provenance trace of the 5 NOT
operands in a frontier diagonal round shows each NOT window is a
composite of 3-4 overlapping MSTOREs (15 distinct contributing stores
across the 5 windows, shared with the a/c windows). Complementing at
store creation costs up to 15 NOTs to save 5 and flips bytes other
windows need normal.

## Corollary

Lane-complementation polarity cannot produce a rung on
`keccak-f1600-24r-evm` within the frontier schedule family; the
frontier's NOT count is within 1 of optimal for that family, and the
remaining 410-gas step must come from a different representation
(e.g. theta/rho memory-window repacking: 57 load/store ops, 13
replication MULs and 12 M02 masks per diagonal round), not from chi
polarity. Contributor compute spent searching polarity assignments
for this target is provably wasted beyond the 69-gas bound.

## Relation to prior work

Open PR #273 audits the older 22,861-gas artifact instruction by
instruction and finds 120 gas of local slack. This note is different
in target (the current 21,460 frontier), method (a polarity lower
bound, not an instruction audit), and conclusion (a named route is
capped at 69 gas regardless of schedule search within the family,
rather than a list of removable sites).

## Limitations

The bound is about polarity within word-parallel packed-row chi as in
the frontier schedule family. It does not bound schedules that pack
chi operands differently (e.g. column words, sublane-mixed polarity
with masks, or the 11-lane layout), where NOTs can be shared
differently — though the per-triple lemma still forces a third op on
every triple with `beta = gamma`. It also does not touch the other
gas budgets (memory traffic, replication MULs, masks), which is where
a future rung would have to come from. Gas figures for the frontier
are from a local EVM simulator that reproduces the credited 21,460
metric; the polarity bound itself is gas-model independent beyond
NOT = 3 gas.
