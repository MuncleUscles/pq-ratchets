# SPHINCS FORS-WOTS EVM Kernel Notes

This note records observations on the pinned `sphincs-fors-wots-evm` baseline (138,223 gas).

The reference implements a fixed-shape SPHINCS+-style verification kernel with reduced parameters (FORS K=10, A=6; WOTS w=4). It performs 129 tweakable Keccak calls.

Potential directions for gas reduction include:
- Unrolling hot loops
- Reducing memory traffic in the Merkle path verification
- Using more efficient Keccak calling conventions

These are exploratory notes only. A machine-checked ratchet is required for credit.
