# Research Note: Gas Analysis of 144-bit leanSPHINCS WOTS+C Leaf Verification

## Target
`leansphincs-144bit-wotsc-leaf-evm`

## Summary
This note analyzes the gas profile of the reference implementation for the 144-bit WOTS+C leaf verification target.

## Observations
- Baseline exec_gas: 75,701
- The verification involves multiple hash chains and ADRS construction.
- Potential optimization areas include reducing memory accesses in the chain loops and packing ADRS fields more efficiently.

## Conclusion
Further ratchet work could target reducing the constant overhead in the WOTS chain iterations.
