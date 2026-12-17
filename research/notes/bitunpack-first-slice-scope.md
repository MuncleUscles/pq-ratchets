# `ethdilithium-bitunpack-evm` is a fixed first-slice kernel, not upstream `unpackZ`

## Claim

The `ethdilithium-bitunpack-evm` ratchet is pinned to the first call of upstream
`bitUnpackAtOffset` only: `coeffBits = 18`, `startBitOffset = 0`, `numCoeffs = 256`,
with a 576-byte slice already extracted by the wrapper. Upstream production
`unpackZ` calls the same function once per response polynomial with
`bitOffset = 4608 * i` for `i = 0 ... l-1`, stepping by `_n * coeffBits`. The
ratchet ABI `bitUnpack18(bytes32[18])` cannot represent those later offsets or
the surrounding `unpackZ` centering loop. Therefore a gas improvement on this
ratchet is an improvement to a fixed-offset slice decoder; it does **not** by
itself improve upstream full `unpackZ` as used by ML-DSA verification.

## Evidence

1. `baselines/ethdilithium-bitunpack-evm/target.json` pins:
   - ABI `bitUnpack18(bytes32[18])`;
   - upstream `ZKNoxHQ/ETHDILITHIUM@f9f4fe1d`, `src/ZKNOX_dilithium_utils.sol`,
     function `bitUnpackAtOffset (+ compact)`;
   - description: "exact unpackZ call shape (576-byte polynomial slice = 256 x
     18-bit fields, coeffBits = 18, startBitOffset = 0, numCoeffs = 256)".
   SHA-256 of the target descriptor used:
   `353e3c6691ab28eb0feb6a1ae79582452c14b353341164ceab331646137bfdb9`.

2. `baselines/ethdilithium-bitunpack-evm/Reference.sol` wraps the upstream code as:

   ```solidity
   function bitUnpack18(bytes32[18] calldata) external pure returns (uint256[32] memory) {
       bytes memory raw = new bytes(576);
       assembly ("memory-safe") { calldatacopy(add(raw, 32), 4, 576) }
       uint256[] memory res = compact(bitUnpackAtOffset(raw, 18, 0, 256));
       ...
   }
   ```

   The third and fourth arguments are constants `0` and `256`. SHA-256 of the
   reference wrapper used:
   `23d48fef0c768eae3de113e1caa0b9ae0b7aed48e8946629a15da8f5dca73bb9`.

3. Upstream `src/ZKNOX_dilithium_utils.sol` at the pinned commit declares:

   ```solidity
   function bitUnpackAtOffset(
       bytes memory inputBytes,
       uint256 coeffBits,
       uint256 startBitOffset,
       uint256 numCoeffs
   ) pure returns (uint256[] memory result)
   ```

   SHA-256 of the fetched upstream file:
   `f0448bafc0e93c45441789cfe1f28eae7f747b818c0fe5b157d779806eced20f`.

4. Upstream's sole caller, `src/ZKNOX_dilithium_core.sol`, initializes
   `uint256 bitOffset = 0;` and inside `for (uint256 i = 0; i < _l; ++i)`
   calls `bitUnpackAtOffset(inputBytes, coeffBits, bitOffset, _n)` and then
   advances with `bitOffset += _n * coeffBits;`. With `_n = 256` and
   `coeffBits = 18`, the step is 4608 bits. SHA-256 of the fetched upstream
   caller file:
   `5e00400b1f6acb8e09ead6422a977cf6c9355f85f5ad66553878bd7925ac0e2c`.

## Reproduction

```sh
cd pq-ratchets-config
shasum -a 256 baselines/ethdilithium-bitunpack-evm/target.json \
                baselines/ethdilithium-bitunpack-evm/Reference.sol
grep -n 'bitUnpackAtOffset(raw, 18, 0, 256)' \
     baselines/ethdilithium-bitunpack-evm/Reference.sol

B=f9f4fe1d84e68304b425e054c273c276fe44ba11
curl -sL "https://raw.githubusercontent.com/ZKNoxHQ/ETHDILITHIUM/$B/src/ZKNOX_dilithium_utils.sol" > /tmp/dilutil.sol
curl -sL "https://raw.githubusercontent.com/ZKNoxHQ/ETHDILITHIUM/$B/src/ZKNOX_dilithium_core.sol" > /tmp/dilcore.sol
shasum -a 256 /tmp/dilutil.sol /tmp/dilcore.sol
grep -n -A2 'function bitUnpackAtOffset' /tmp/dilutil.sol
grep -n -C3 'bitUnpackAtOffset(inputBytes' /tmp/dilcore.sol
grep -n 'bitOffset += _n \* coeffBits' /tmp/dilcore.sol
```

## Why this matters

The README describes every full-production reference as upstream's production
code at full production parameters. For this target the descriptor does disclose
the fixed `startBitOffset = 0` call shape, but the resulting ratchet still tests
only one of the `l` production calls and omits both the nonzero-offset decode
path and the surrounding centering loop. Jury members should therefore treat
gas reductions here as slice-kernel improvements, not as upstream `unpackZ`
improvements.

## Limitations

This note does not claim the wrapper is miscompiled or that the checker is
wrong. It only records the scope mismatch between the fixed-offset ratchet ABI
and upstream's looped production caller.
