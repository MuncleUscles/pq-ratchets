# The `leanpcs-privacy-piop-sumcheck-evm` reference is not its pinned upstream, and its `pcsClaim` is not a `PCS_claim` hash

**Track:** `pq-ratchets`, target `leanpcs-privacy-piop-sumcheck-evm` (Epoch 3, Policy v8
`8f4edd4e…a078`; `reference_hash` `6fc040e9…a87cd`; `Reference.sol` SHA-256 `3d3d840f…cf8ec9`).

**Kind:** research note — upstream-discrepancy audit with a source-derived counterexample.

**Claim in one line.** The enrolled reference is pinned in `target.json` to
leanEthereum/leanPCS@`38432076` `eip-draft_leanPCS.md` · `verifyPrivacyPiop (6-round GF(2^128)
sumcheck PIOP + Fiat-Shamir + PCS_claim)`, and the README calls it "Full production size" and an
"EIP-8141/8288 `PCS_claim` verifier". The pinned file contains no such function, no sumcheck, no
privacy/nullifier protocol, and no verifier at all: its Reference Implementation section is
"TODO" and version 1 (ZK-WHIR) is "not specified here yet". What the reference actually implements
— a repo-authored 6-round degree-2 sumcheck over GF(2^128) with a `poolRoot`/`nullifier`
transcript and `pcsClaim = keccak256(32-byte commitment ‖ z0..z5 ‖ 32-byte finalEval word)` —
matches neither the EIP draft's claim format nor the implemented prototype's: the 160-byte
preimage it hashes is not a well-formed `PCS_claim` for any `n` under either format, so a caller
cannot declare its output as a `PCS_SCHEME` dependency payload.

## 1. Discrepancy table (every row read from source at the pinned commits)

Pins: upstream `eip-draft_leanPCS.md` SHA-256 `021c9fe9…90e3b`, `docs/PCS_CLAIM.md`
`85f99d65…27181`, `docs/membership/PROTOCOL.md` `91176ced…fe83`, `eip-draft-mulfield.md`
`72910ba1…befc`, all at leanPCS@`38432076ad4b8154f427f4e0eb851e8f799d8dc3`; enrolled
`baselines/leanpcs-privacy-piop-sumcheck-evm/{Reference.sol,target.json}` in pq-ratchets `main`.

| quantity | upstream EIP draft @`38432076` | upstream implemented prototype (same commit) | enrolled `Reference.sol` |
|---|---|---|---|
| named function / protocol | none: `verifyPrivacyPiop`, `sumcheck`, `nullifier`, `poolRoot` occur 0 times; Reference Implementation is TODO; v1 ZK-WHIR unspecified; claims are EIP-8288 dependencies the block proves | `crates/pcs_claim` WHIR opening; membership quotient, "**no sumcheck**", 3 claims, transcript `pcs-quotient-kc3` | invented `verifyPrivacyPiop(bytes32,bytes32,bytes32,uint256,uint256[18],uint256)`, 6-round degree-2 sumcheck, one claim hash |
| field | E = GF(2^128), K = GF(2)[Y]/(Y^64+Y^4+Y^3+Y+1), E = K[X]/(X^2+YX+1) | E = GF(2^192) = K[X]/(X^3+X+1), K = GF(2^64) | GF(2^128) tower as in the draft (this row matches the draft, not the prototype) |
| variables n | well-formed `1 <= n <= MAX_PCS_VARIABLES = 32`; v1 supported n unspecified | v1 supports `15 <= n <= 28`; outside is never proven | fixed 6 rounds (n = 6 implied), below the prototype range, support in v1 unknown |
| commitment | 64 B = `root` (32 B) ‖ `ood` (32 B, two out-of-domain answers) | 56 B = `root` (32 B) ‖ `ood` (24 B, one answer) | 32 B `pcsCommitment` only; no OOD slot anywhere in the ABI |
| claim bytes | `version ‖ n ‖ commitment ‖ point ‖ value` = `82 + 16n` B | same layout = `82 + 24n` B | hashed preimage `commitment ‖ z0..z5 ‖ finalEval` = 160 B; no version, no n |
| point / value encoding | 16 B big-endian elements | 24 B big-endian elements | point 16 B big-endian (matches draft); value a full 32 B word (16 zero bytes ‖ 16 B) |
| dependency payload | `keccak256(PCS_claim)` | `keccak256(PCS_claim)` (`PcsClaim::hash`) | `pcsClaim` = keccak256 of the 160 B non-claim preimage above |
| transcript | seeded by `keccak256(PCS_claim)`; "absorb the whole commitment" (root **and** ood) before challenges | leanVM Keccak duplex from `keccak256(PCS_claim)` | `keccak256(poolRoot ‖ nullifier ‖ pcsCommitment ‖ initialClaim)`, then per-round `keccak256(state ‖ c0 ‖ c1 ‖ c2)`, `alpha = low128(state)`; no separator, version, n, or ood |
| statement binding | `pcs_verify` MUST return false if ill-formed and MUST check `f(z^(0))`, `f(z^(1))`, `f(point)` in one opening | one WHIR opening proves `f(z) = ood`, `f(point) = value`; membership binds `(y, root)`, warns a nullifier app needs its own signal | `poolRoot`/`nullifier` only hashed into the initial state — never checked against a path, derivation, or each other; no opening checked |
| failure semantics | false on ill-formed / unsupported n | `verify` rejects out-of-range n | returns `(pcsClaim, ok)` with `ok = 0` on bad sumcheck/terminal value, `pcsClaim` emitted regardless; reverts only on nonzero top-128 bits |
| zero knowledge | v1 is ZK-WHIR, unspecified | membership ZK only under the ZK-PCS assumption; the quotient itself reveals messages | plain revealed sumcheck polynomials; no masking, no WHIR opening present |

So the kernel is not upstream's code at any parameter set: it is a repo-authored sumcheck
fragment wearing the draft's field and the prototype's privacy vocabulary. The `target.json`
`upstream.function` string, "Full production size", and "EIP-8141/8288 `PCS_claim` verifier"
labels are unsound for it. (Epoch 1 targets are honestly labelled synthetic; this one is not.)

## 2. Counterexample: `ok = 1` for an arbitrary commitment, and the emitted hash is not a claim hash

The reference checks, per round, `P_r(0) ⊕ P_r(1) == runningClaim` for
`P_r(X) = c0 ⊕ c1·X ⊕ c2·X^2` (so `P_r(0) ⊕ P_r(1) = c1 ⊕ c2` in characteristic 2), updates
`runningClaim = P_r(alpha_r)`, and finally `runningClaim == finalEval`. Take

```
poolRoot = 0xaaaa…aa (32 B)   nullifier = 0xbbbb…bb (32 B)   pcsCommitment = 0x1111…11 (32 B)
initialClaim = 0   sumcheckPolys = 18 zero words   finalEval = 0
```

Every check is `0 == 0` and `runningClaim` stays 0 for any challenge, so `ok = 1` — for
**every** `poolRoot`/`nullifier`/`pcsCommitment`, only the challenges changing. `ok` alone thus
attests nothing about any pool, nullifier, or commitment. (Expected of a PIOP fragment, whose
terminal evaluation the caller must still open; the failure is in what it hands the caller.)

The challenges and output, computed by transcribing the transcript in `Reference.sol` (Keccak-256
only; the zero polynomials need no field multiplication):

```
z0 = 59524040e32d3a2420ff195d0e0abed6   z3 = ca7feddb09a2f0ad09f15fd9d65939c8
z1 = 4a39488c866adb11323e1fa6d7421f73   z4 = daec0dae33baf9b9d6157c23d7ac7974
z2 = 05f0d2a030f86cff50c7f35f696302b7   z5 = 1b8abf733f52e383e8047fe4c7719078
pcsClaim = 6c2155a5d40fb8fd8b996bbdbb45f33300c6e04f53e7a20776509bfd82b4a678
```

`pcsClaim` is `keccak256` of a 160-byte preimage
(`1111…11 ‖ z0 ‖ … ‖ z5 ‖ 00…00`, full hex in §5). But a well-formed `PCS_claim` is
`82 + 16n` bytes in the draft and `82 + 24n` bytes in the prototype, and 160 is neither for any
integer `n` (`82 + 16n = 160` gives n = 4.875; `82 + 24n = 160` gives n = 3.25). The preimage
also has no version or n byte, carries only half (draft) or 32/56 (prototype) of the commitment,
and pads the value to 32 bytes. Declaring this `pcsClaim` as a `PCS_SCHEME` payload would
require a second preimage that is a well-formed claim — i.e. breaking Keccak-256 preimage
resistance — so in practice the kernel's output cannot be used as the dependency payload the
README advertises.

## 3. The converse: a well-formed claim is not representable

Take the draft-format claim closest to §2: `version = 1`, `n = 6`,
`commitment = 0x1111…11 ‖ 0x2222…22` (root ‖ ood), `point = z0..z5`, `value = 0`. It is
178 bytes and hashes to `b5a90e23dbaccb10da44fb1f6f7abaccb72e039c4f684c094cffcea321392804`,
not the kernel's `6c2155a5…`. No input to `verifyPrivacyPiop` can express it: the ABI has no
version, n, or ood slot, and the commitment argument is truncated to the 32-byte root. A
prototype-format claim is further still: at the supported `15 <= n <= 28` it is 442–754 bytes
with 24-byte GF(2^192) coordinates, which the kernel's canonical-128-bit slots reject (nonzero
top bits revert). The kernel and the upstream claim format are disjoint in both directions.

One upstream rule is violated even before format: the draft requires absorbing **the whole
commitment** (root and ood) before drawing challenges, because hashing only the root lets the
prover choose `ood` after seeing them and multiplies the soundness error by the number of
polynomials the root matches. Here the ood answers are absent from ABI, transcript, and hash.

## 4. Consequence for the track

- The `exec_gas` frontier (baseline 276,027; 25,710 at PR #152) remains valid as equivalence to
  *this* reference; nothing here is a faster artifact, and no rung's proof is impugned.
- But its stated provenance (upstream `verifyPrivacyPiop`, "full production size", "`PCS_claim`
  verifier", "privacy / Merkle-nullifier proofs") is incorrect. A consumer treating a credited
  rung as audited leanPCS, or wiring `pcsClaim` into a dependency frame, is misled.
- Fixing provenance requires a target change, not a rung: either relabel the kernel as a
  synthetic Epoch-1-style sumcheck fragment, or re-pin to a real upstream artifact (e.g. the
  prototype's claim packing / `DeclaredClaim` check, or the membership quotient) with its actual
  field, n range, and 56/64-byte commitment. Merely reformatting `pcsClaim` to
  `01 ‖ 06 ‖ root ‖ ood ‖ z0..z5 ‖ value` would still leave n = 6 outside the prototype's
  supported range and of unknown support in the unspecified v1.

## 5. Reproduce

Source readings at the §1 pins plus one Keccak-256 transcription:

1. Fetch `eip-draft_leanPCS.md`, `docs/PCS_CLAIM.md`, `docs/membership/PROTOCOL.md`,
   `eip-draft-mulfield.md` at leanPCS@`38432076` and check the SHA-256 pins in §1; grep the
   draft for `verifyPrivacyPiop|sumcheck|nullifier|poolRoot` (0 hits) and read its PCS-claims,
   well-formedness, and absorb-the-whole-commitment sections.
2. Read `baselines/leanpcs-privacy-piop-sumcheck-evm/{Reference.sol,target.json}` and the README
   target section; confirm the ABI, the 6-round loop, the transcript, and the 160-byte
   `keccak256(0x400, 160)` preimage layout.
3. Recompute §2: `state = keccak256(0xaa…aa ‖ 0xbb…bb ‖ 0x11…11 ‖ 0^32)`; six times
   `state = keccak256(state ‖ 0^96)`, `z_r = low128(state)`; then
   `pcsClaim = keccak256(0x11…11 ‖ z0 ‖ … ‖ z5 ‖ 0^32)`. The full preimage is
   `111111111111111111111111111111111111111111111111111111111111111159524040e32d3a2420ff195d0e0abed64a39488c866adb11323e1fa6d7421f7305f0d2a030f86cff50c7f35f696302b7ca7feddb09a2f0ad09f15fd9d65939c8daec0dae33baf9b9d6157c23d7ac79741b8abf733f52e383e8047fe4c77190780000000000000000000000000000000000000000000000000000000000000000`
   (160 bytes), hashing to `6c2155a5…a678` above. Length arithmetic: 160 ∉ {82+16n} ∪ {82+24n}.

## 6. Limitations

- Provenance/format only: **not** a break of leanPCS, WHIR, or the membership protocol, nor a
  claim that the sumcheck is unsound as a PIOP fragment — a caller independently opening
  `finalEval` at `(z0..z5)` against a full commitment could compose it soundly, just not via
  the emitted `pcsClaim` or the upstream dependency format.
- "Cannot be declared" means the hashed preimage is ill-formed for every n; it does not rule out
  a hypothetical Keccak-256 second preimage that is well-formed, whose existence would itself be
  a preimage break.
- The §2 output values are derived by transcribing `Reference.sol`'s transcript (Keccak-256
  verified against the empty-string and `abc` test vectors), not by replaying the reference
  bytecode; the `ok = 1` conclusion needs no field arithmetic and follows from the source by
  inspection. Equivalence-proved frontier artifacts inherit the reference semantics.
- Sources are the two pinned repositories and the four upstream documents above; this is not an
  exhaustive review of leanPCS branches after `38432076`, where the draft format may yet change.
