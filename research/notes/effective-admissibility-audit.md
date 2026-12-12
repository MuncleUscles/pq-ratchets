# Arithmetically open, effectively closed: gas floors and checker walls on three pq-ratchets targets

**Track:** `pq-ratchets`, Policy v8 `equivalence-ratchet-v1` (SHA-256 `8f4edd4e8703549f8a25c23c5c75227e9e5bfccd456765f7288f408e7987a078`). **Kind:** research note: measured audit (segment lower bounds, opcode-census floor, hosted-checker tractability). **Targets:** `mldsa-nttinv256-packed-evm`, `shake256-keccak-perm-evm`, `ethfalcon-core-evm` (+ `mldsa-nttfw256-packed-evm` witness).

**Claim.** A rung must clear three gates: arithmetic (`hard_bound <= m <= best - min_step_delta`), gas reachability (a family artifact attains `m`), proof reachability (pinned checker proves equivalence in budget). Each target audited is arithmetically open but blocked at another gate. `mldsa-nttinv256`: preserving reschedules save ~50-150 vs 530 step (passA 867 vs 832, passB 1,348 vs 1,301, ingress at bound); the 32,275 candidate clearing the step was SIGKILLed in 100s (#476), frontier passes ~78s. `shake256`: 3,443 floor (pair floor 35x36 + theta/chi/addressing; ~3,120 relaxed) above 2,935 ceiling. `ethfalcon-core`: gas-clearing splices 180,249 (#348) and 175,150 (#489) died at 1,500s timeout / 517s SIGKILL despite untouched NTT butterflies — code locality is not proof locality. Arithmetic counts alone overstate rungs; the conjunction binds, each conjunct needs its own remedy.

## 1. Three gates

Admission: `hard_bound <= m <= best - min_step_delta` (1), checked at registration and finalize. PR #482 evaluates (1) for 21 v8 targets (50 rungs `nttinv256`, 2 `shake256`, 13 `ethfalcon-core`); undisputed here, but (1) is only necessary:

- **Gas:** artifact within format caps (EIP-170; 2,048 B for shake256) attains `m` in `exec_gas`. Floor above cap closes target physically.
- **Proof:** `evm-equivalence-v1` proves equivalence in 1,560s hosted budget (fails closed on `unknown`/kill). Unprovable earns nothing.

**Effectively open** = one artifact clears all three. §2 bounds, §3 floor, §4 preflight, §5 conjunction, §6 reproduction, §7 limits.

| target | best | step | cap | hard | rungs | gate |
|---|---:|---:|---:|---:|---:|---|
| `mldsa-nttinv256` | 32,951 | 530 | 32,421 | 6,000 | 50 | proof |
| `shake256-keccak-perm` | 3,655 | 720 | 2,935 | 2,000 | 2 | gas |
| `ethfalcon-core` | 199,529 | 13,000 | 186,529 | 25,000 | 13 | proof |
| `mldsa-nttfw256` wit. | 29,374 | 490 | 28,884 | 6,000 | 47 | proof |

Frontiers: `...-duallazy-msize-32951` (#325), `shake256-...-4lane-3655` (#226), `ethfalcon-core-regtranspose-199529`. Prague `exec_gas` reproduced exactly by per-PC harness.

## 2. `mldsa-nttinv256`: within ~50-150 of scheduling floor

Frontier 32,951 gas/24,514 B: straight-line packed inverse NTT, action sequence over DAG. *Pure reschedule* = permute actions, keep expression atoms — expected to inherit ~78s checker pass.

**Method:** 14-30-action windows, beam search + admissible heuristic (core gas + materialisation/copy/pop minima: stack value >=1 materialisation, k-use >=k-1 copies, dead >=pop). Heuristic never overestimates, so equality certifies optimality; summed gaps bound saving. Pipeline reproduces frontier byte-for-byte (32,951) unloaded.

| segment | frontier | LB | gap |
|---|---:|---:|---:|
| ingress [0:37]/[20:57] | 113/129 | 113/129 | 0 |
| ingress total | 233 | 233 | 0 |
| passA | 867 | 832 | 35 |
| passB | 1,348 | 1,301 | 47 |
| passB0 [100:131] | 101 | 101 | 0 |
| passB0 [0:29],[200:229] | - | - | none |
| best passA1 beam | 873-879 | 867 | not beaten |

Ingress 233=120 core+113 stack at bound (24 materialisations incl. 3 `MSIZE`, 10 `DUP`s, 6 `SWAP`s). passA gap 35 = sum-fetch (butterfly ~68 vs 66-69 bound); passB gap 47 (12x68+4x48+8x32+39 loads+48 stores+3 ~1,354 vs 1,301); passB0 [100:131] optimal 101=101. On-stack handoff (passA->passB0 etc.) depth-limited (~9 values): gross ~108, net ~50-80. **Ceiling ~50-150 < 530** (>=380 short; leapfrog <=29,504 needs 3,447 vs max ~2,000). Frontier was beam-scheduled; no slack left.

**Proof gate:** `m=(diff*tw2)&M32` gives 32,275 (146 below cap), exact on 135 valid+edge cases, solc 0.8.37 byte-exact rebuild — but atoms change: local OOM exit 137/6 GiB/~305s, hosted #476 **SIGKILL 100s**. Preserving <=150<530; clearing unprovable. Same mode: lazy-ADD here, folded-constant forward (§4).

## 3. `shake256`: 3,443 floor > 2,935 ceiling

Frontier 3,655/1,789 B (#226): 3-round Keccak slice, 4-lane SWAR (25 lanes/7 words), rho via shared two-lane `MUL`s. Pair floor:

| pair part | gas |
|---|---:|
| mask+`AND` | 6 |
| `PUSH`+`MUL` | 8 |
| `DUP` | 3 |
| `PUSH`+`MSTORE` x2 | 12 |
| `PUSH`+`SHL` | 6 |
| **total** | **35** |

24 rho rotations => 36 pairs/3 rounds => >=1,260 scatter. Census: 49 `MUL`s = 36 pair+2 RC+11 single. Per-PC run reproduces 3,655 (`PUSH`370/1,110 `DUP`188/564 `MSTORE`121/363 `XOR`87/261 `MUL`49/245 `MLOAD`72/216 `AND`66/198 `SHL`56/168 `SHR`46/138 `SWAP`40/120 `NOT`21/63 exp.42).

| component | LB |
|---|---:|
| scatter 36x35 | 1,260 |
| singles/identity | 120 |
| theta (60 XOR=180+rotl1~90+D 45) | 300 |
| chi+fetches (189+126) | 315 |
| iota/RC | 60 |
| ingress+guard | 170 |
| exit+expansion | 240 |
| addressing+stack | 978 |
| **floor** | **3,443** |

Slack 212; rung needs 720; zero slack still 508 above ceiling. **Stack-resident escape** (#410: `PUSH`31.9% `DUP`/`SWAP`21.5% mem 17.0%): dropping pair `MSTORE`s nets pair ~26 after permutation work; relaxed floor ~3,120, still ~185 above ceiling — movement *is* the permutation. **Unroll witness:** 3,504 gas at 2,582 B (over cap): -151 gas/+793 B (~5.25 B/gas); 720 gas => ~5,570 B. Reopen: scatter <35/pair representation, or fractional-step policy (#482).

## 4. Tractability: expression change predicts SIGKILL

| candidate | gas/cap | change | hosted |
|---|---|---|---|
| nttinv frontier | 32,951 | - | pass ~78s |
| nttinv tw2 #476 | 32,275/32,421 | atoms replaced | **SIGKILL 100s** |
| nttfw folded #357 | 28,798/28,884 | `C=tw*QINV` | **SIGKILL 96s** |
| falcon splice #348 | 180,249/186,529 | norm->SWAR | **timeout 1,500s** |
| falcon splice #489 | 175,150/186,529 | SWAR v2, butterflies same | **SIGKILL 517s** |
| normalize512 safe | 70,478/69,404 | none | pass, saves 2,444<3,000 |
| normalize512 ADDMOD | 69,198/69,404 | centering | OOM local |
| sphincs safe | 16,848/15,657 | none | pass, saves 189<1,380 |

Every clearing change failed; every preserving build passed, missed step (8 attempts, 4 targets; normalize512/sphincs = clean controls). Splice locality fails: #489 kept butterflies/interface, SIGKILL 517s — SWAR norm subformula needs wide-multiply discharge anywhere. Failures fast/total (96-517s; local OOM 176-481s vs frontier tens of s). Rule: **budget proof, not just gas** — classify by (a) preserving ceiling (§2), (b) new atoms needed? (a)<step+(b) => proof-closed; work where (a)>=step or atoms checker-friendly.

## 5. Conjunction

| target | rungs | gas? | proof? | open? | reopen |
|---|---:|---|---|---|---|
| nttinv256 | 50 | 32,275 yes | no; ~150<530 | **no** | proof-friendly >=530 / Montgomery lemmas |
| shake256 | 2 | 3,443/~3,120 no | yes | **no** | scatter <35 / fractional step |
| ethfalcon-core | 13 | 175,150 yes | no 517s/1,500s | **no** | preserve norm / SWAR support |
| whir-pcs (#482) | 0 | - | - | no | policy |
| keccak24 | 0 | floor 38,400 no | - | no | format |

"245 rungs" mixes policy/representation/checker blocks. Skip scheduling on nttinv, SWAR on shake256, splice resubmits sans proof argument. Levers: fractional steps, checker lemmas, 3-gate `pnp list`.

**vs prior notes:** #482 = gate 1 only (caps reused, gates 2-3 added here); #410 = census + stack proposal (priced here, still fails). Neither bounds nttinv scheduling nor classifies tractability cross-target.

## 6. Reproduce

2026-12-12, Prague, solc 0.8.37+f401782d, revm 1.7.1, Z3 5.5.0.

1. **Windows:** `.open-math/open-policy.json` @ `MuncleUscles/pq-ratchets@main` + `pnp list`; cap=best-step, rungs=floor((best-hard)/step) (#482 §7).
2. **nttinv:** disassemble `research/artifacts/mldsa-nttinv256-duallazy-msize-32951.json`; segments ingress/passA/passB/passB0; bound (24 mat. incl. 3 `MSIZE`, 10 `DUP`, 6 `SWAP`) vs 113/129, 867/832, 1,348/1,301, 101=101; beam finds no passA1<873; `pnp check` ~78s; #476 SIGKILL 100s.
3. **shake256:** per-PC run `shake256-keccak-perm-4lane-3655.json` => 3,655 + §3 census; pair 3+3/3+5/3/3+3/3+3/3+3=35; 24 rho (FIPS 202)=>36 pairs; witness 3,504/2,582 B (MUL45 AND60 SHL54 SHR42 SWAP35).
4. **Tractability:** preflight #476 100s, #357 96s, #348 1,500s, #489 517s; local OOM 137/6 GiB; §1 caps.

## 7. Limitations

§3 bounds packed-SWAR family under 2,048 B, not all programs <=2,935 (outside-family needs own table). §2 bounds pure reschedules; same-atom DAGs bounded via unit bounds only; 32,275 wall empirical, not impossibility. SIGKILLs are budget-relative (1,560s/6 GiB) — lemmas/budget could reopen §4. Snapshot 2026-12-12; recompute caps if rungs land. Sources: pq-ratchets v8/artifacts/preflight, FIPS 202, authors' measurements; not exhaustive review.

## References

`MuncleUscles/pq-ratchets` AGENTS/README + `.open-math/open-policy.json` (v8); PR #482 windows; PR #410 shake256 anatomy; `keccak24-and-gate-floor.md`; PRs #325/#226 frontiers, #476/#357/#348/#489 preflight, #448/#498 walls; FIPS 202; FIPS 204.

*Originality: 3-gate admissibility; nttinv bounds (233 at bound, 867/832, 1,348/1,301, 101=101, ceiling 50-150<530); shake256 pair 35 + floor 3,443 (~3,120 relaxed) + slope; atom-preservation classification — first here to authors' knowledge. #482/#410/keccak24/#448/#498 credited prior art.*
