# A slot-collision certificate for single-product ML-DSA unpacking

The ML-DSA-44 unpackZ kernel reads eight consecutive 18-bit fields from an 18-byte string. PR 224 gathers these fields with two modular multiplications before a fixed byte exchange. Can one modular product gather the entire 144-bit window if we choose a different Mersenne modulus or rearrange the eight slots?

**Result.** In both geometries below, every multiplier fails for every modulus of the form 2^k−1 whose residue can contain the layout in a 256-bit EVM word. The conclusion even allows an arbitrary permutation of the eight destination slots and arbitrary bit order *within* each slot. This rules out changing only the width, multiplier, placement and final mask to obtain that fusion.

**Exact model.** X is the big-endian integer loaded from those 18 bytes, with no other data present. Its bit a belongs to little-endian packed field floor((8(17−floor(a/8)) + (a mod 8))/18). The gather masks the selected positions of (X·M mod (2^k−1)). The destination is either the low 18 bits of eight adjacent 32-bit slots or the inverse image of those positions under PR 224's final delta swap. The relative positions are fixed. A uniform output translation and an input rotation within the residue are immaterial because we test every relative rotation. We do not permit wrapping the output layout around the word boundary.

**Certificate argument.** Reduce M modulo the modulus. Zero fails on every nonzero basis input. For each set bit s of a nonzero reduced M, the basis input X=2^a produces a set bit at (a+s) mod k. This follows from cyclic rotation of the k-bit residue. Other multiplier bits rotate to different positions, so they cannot erase this hit. If two input bits from different fields hit the same destination slot under this shift, the multiplier fails: the slot would need to represent both fields. The checker finds such a conflict for *every* possible s, independently of any lane assignment. No enumeration of 256-bit multipliers, carry approximation or random sampling is involved.

**Reproduction.** Run the Python 3 listing below as a script with assertions enabled. Both normalized supports span 242 bits. For each support the checker rejects all 3,735 shifts over k=242 through 256 inclusive. The two positive controls exercise an attainable layout and its relabeling.

**Scope and prior work.** [PR 224](https://github.com/MuncleUscles/pq-ratchets/pull/224) supplies the actual gather and delta-swap mask. [PR 352](https://github.com/MuncleUscles/pq-ratchets/pull/352) reports a basis test at k=256 for one order plus 20,000 sampled permutations. The incremental result here is the slot-level obstruction independent of permutation, the entire admissible Mersenne-width range, two explicit layouts and executable reproduction. No new gas score is claimed. Non-Mersenne moduli, other post-permutations, several products, or preprocessing that mixes input bits require different arguments.

~~~python
"""Basis-input obstruction for 8x18-bit ML-DSA gather into 32-bit slots."""

def input_field(bit):
    # EVM big-endian word made from 18 consecutive FIPS little-endian bytes.
    return ((17 - bit // 8) * 8 + bit % 8) // 18


def slots_before_swap():
    # The credited #224 kernel applies this involution after the gather.
    mask = 0x3fc000003fc00000ff000000ff000003fc000003fc00000ff000000ff
    result = {}
    for pos in range(256):
        bit = 1 << pos
        delta = ((bit >> 16) ^ bit) & mask
        image = bit ^ delta ^ (delta << 16)
        assert image.bit_count() == 1
        dst = image.bit_length() - 1
        if dst % 32 < 18:
            result[pos] = dst // 32
    assert len(result) == 144
    return result


def compatible_shift(width, shift, slots):
    # Any dirty basis hit remains present for a one-hot input, independent of
    # other multiplier bits: multiplication by 2^a is rotation mod 2^k-1.
    assignment = {}
    for bit in range(144):
        slot = slots.get((bit + shift) % width)
        if slot is None:
            continue
        field = input_field(bit)
        if slot in assignment and assignment[slot] != field:
            return False
        assignment[slot] = field
    return True


def verify():
    for name, slots in (
        ("direct", {i: i // 32 for i in range(256) if i % 32 < 18}),
        ("before delta swap", slots_before_swap()),
    ):
        # A fixed output shift lets us subtract min(slots) without loss.
        origin = min(slots)
        slots = {key - origin: value for key, value in slots.items()}
        widths = range(max(slots) + 1, 257)
        tested = 0
        for width in widths:
            for shift in range(width):
                assert not compatible_shift(width, shift, slots), (name, width, shift)
                tested += 1
        print(f"{name}: k={widths.start}..256, {tested} impossible rotations")
    # Controls: a 144-bit packed identity map admits shift 0, and a
    # permutation of the destination labels does not change compatibility.
    identity = {bit: input_field(bit) for bit in range(144)}
    assert compatible_shift(256, 0, identity)
    assert compatible_shift(256, 0, {i: 7 - s for i, s in identity.items()})


if __name__ == "__main__":
    verify()

~~~
