# Gas Breakdown of 144-bit `leanSPHINCS` WOTS+C Leaf Verification on the EVM

## Summary
We analyze the EVM execution-gas bottlenecks in `verifyWotsC144` (`leanEthereum/leanVM@b813e679`, `baselines/leansphincs-144bit-wotsc-leaf-evm/Reference.sol`), which has a Solidity reference baseline of **75,701 gas** and a live ratchet frontier of **5,716 gas**.

## Measured & Structural Bottlenecks
1. **50 `abi.encodePacked` allocations (~50,000+ gas):**
   - `Reference.sol` allocates a fresh `bytes` buffer for `enc` (72 bytes), each of the 48 `stepChain` `keccak256` calls (68 bytes each), and `otsLeaf` (338 bytes).
   - Replacing `abi.encodePacked` with a static scratchpad at `0x80..0x1d2` and direct `return(0x00, 0x40)` eliminates all dynamic memory allocations.
2. **288 byte-by-byte array writes:**
   - `walkChains` copies 16 × 18 = 288 bytes one byte at a time (`packedEnds[18 * i + b] = y[b]`).
   - Direct 32-byte `mstore(ptr, y)` with `ptr += 18` reduces this to 16 `mstore` instructions.
3. **Branchless vs. Symbolic-Bound Loops under `evm-equivalence-v1`:**
   - Keeping the inner `s = 0..2` loop branchless (`421` bytes runtime) passes Z3 equivalence cleanly at **12,572 gas**, whereas symbolic loop bounds (`s = d..2`) exhaust the Z3 path budget.
   - Reaching the **5,716 gas** frontier requires further eliminating per-iteration loop/Keccak overhead while preserving Z3 tractability.
