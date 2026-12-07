# Epoch 2 ML-DSA-44 Ratchet Headroom and Step-Budget Audit

## Scope
Non-formal quantitative analysis of the three Epoch 2 upstream-pinned `ZKNOx/ETHDILITHIUM` (`@f85ca80c`) targets in `pq-ratchets` (`Policy v8`, `solc 0.8.37+commit.f401782d`, `--evm-version prague`, `require_source: true`):
- `mldsa-nttfw256-packed-evm` (`nttFw(uint256[64])`, selector `0x5b69892b`)
- `mldsa-nttinv256-packed-evm` (`nttInv(uint256[64])`, selector `0xb67233f5`)
- `mldsa-unpackz256-packed-evm` (`unpackZ(bytes32[72])`, selector `0x7bdef709`)

## Frontier Headroom & Rung Capacity
| Target | Baseline `exec_gas` | Min Step | Hard Bound | Total Headroom (`base - bound`) | Max Theoretical Rungs (`floor`) | Full-Sig Gas (`calls * base`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `mldsa-nttfw256-packed-evm` | 48,810 | 490 | 6,000 | 42,810 | 87 | 244,050 |
| `mldsa-nttinv256-packed-evm` | 52,828 | 530 | 6,000 | 46,828 | 88 | 211,312 |
| `mldsa-unpackz256-packed-evm` | 76,592 | 770 | 6,000 | 70,592 | 91 | 76,592 |

## Key Observations
- Each target enforces a hard lower bound of `6,000` `exec_gas` and a minimum improvement step of roughly `1%` of baseline (`490`, `530`, and `770` gas respectively).
- Because each ML-DSA-44 signature verification invokes forward NTT 5 times, inverse NTT 4 times, and `unpackZ` once, per-call `exec_gas` reductions scale multiplicatively across full signature verification.

## Limitations
Non-formal research note (`kind: "research-note"`). Computes arithmetic headroom from documented Epoch 2 target parameters; no compiled bytecode or Lean 4 proof is claimed.
