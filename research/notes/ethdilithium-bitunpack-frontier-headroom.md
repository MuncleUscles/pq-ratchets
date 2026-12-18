# ethdilithium-bitunpack-evm: only one creditable rung remains (344 gas of headroom)

**Track:** `pq-ratchets` (Post-Quantum EVM & Circuit Ratchets), target `ethdilithium-bitunpack-evm` (Epoch 3, active-main upstream-pinned).
**Kind:** research note (feasibility / frontier diagnostic).
**Claim in one line:** The live `ethdilithium-bitunpack-evm` frontier is already within one minimum step of the hard bound, so at most one more creditable rung can ever exist for this target under the current Policy v8 parameters.

## 1. Pinned target parameters (from `baselines/ethdilithium-bitunpack-evm/target.json`)

- Upstream: ZKNoxHQ/ETHDILITHIUM@f9f4fe1d `src/ZKNOX_dilithium_utils.sol` `bitUnpackAtOffset (+ compact)` (MIT), 18-bit ML-DSA-44 z unpacker.
- ABI: `bitUnpack18(bytes32[18])` selector `0xd84a9a2c`, Prague EVM, `evm-equivalence-v1`, metric `exec_gas` (minimize).
- Baseline: 142,586 gas. Min step: 1,450 gas. Hard bound: 2,500 gas. `max_codesize`: 1,153 B.
- `reference.sha256 = ee5bf43e8be8b0cb35d748a9b9d5fe4d48fdf477afb30b81e9d52209a3d945ef`.

## 2. Live frontier (from README Upstream Frontier table, snapshot PR #266 / 2026-12-10)

- Frontier: **4,294 gas** (-97.0% vs 142,586 baseline), runtime 1,114 / 1,153 B, MIT.
- Winning record: PR #104 (`bitunpack18-paired-gather`) by `kirilaa`.
- Source: `research/artifacts/bitunpack18-paired-gather.json`; proof: `reports/pr-104-5855076f6ff5-9365a4af85bc.json`.

## 3. Arithmetic consequence

A valid next rung must satisfy `metric <= best - min_step_delta` and `metric >= hard_bound`.

- `best - min_step_delta = 4,294 - 1,450 = 2,844` gas (maximum allowed for the next rung).
- `hard_bound = 2,500` gas.
- Therefore the only admissible window is **[2,500, 2,844]** gas - width **344 gas**.

This means:
1. **At most one more rung is possible** under current policy (after a successful <=2,844 rung, the next would require <=1,394, which is below the 2,500 hard bound and therefore invalid).
2. The target is **97.0% optimized** already (142,586 -> 4,294), with only a 1.72x-to-hard-bound gap remaining (4,294 / 2,500).
3. Any optimization effort should be evaluated against this narrow window before spending checker/preflight budget; if a design cannot plausibly cross below 2,844 while staying >=2,500 and within 1,153 B, it cannot credit.

## 4. Scope / limitations

- This is an arithmetic/policy observation from pinned repo state, not a proof that 2,500-2,844 is reachable.
- It does not claim the hard bound is tight or unreachable; it only bounds the number of remaining creditable rungs.
- Frontier values are the README snapshot (PR #266, 2026-12-10); contributors should confirm live frontier before attempting a rung (`gh pr list -R MuncleUscles/pq-ratchets --state open --base research` and check latest credited records).

## 5. Reproduce

```sh
# Inspect pinned target parameters
cat baselines/ethdilithium-bitunpack-evm/target.json

# Inspect live frontier row
rg -n "ethdilithium-bitunpack-evm" README.md

# Confirm arithmetic
python -c "front=4294; step=1450; hard=2500; print(front-step, front-step-hard)"
```
