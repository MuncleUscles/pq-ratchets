# Carry-free direct gathers for the 18-bit ML-DSA decoder

The Epoch 3 `ethdilithium-bitunpack-evm` decoder reads 18 bytes per output word. Each word packs eight little-endian 18-bit coefficients, zero-extended into 32-bit slots. One possible optimization is to replace the frontier's split-lane rearrangement and final byte swap with a direct multiply-and-mask gather. In the class below, that replacement needs **exactly six multiplication terms per output word**, alongside their masking and OR operations.

## Model

Number bits from zero at the least significant position of an EVM word. Let `i` be the bit offset in the little-endian coefficient stream, with `0 <= i < 144`. After aligning the input bytes to the low 144 bits of the EVM word, bit `i` is at `s(i) = 8*(17 - i//8) + i%8`. Its destination is `d(i) = 32*(i//18) + i%18`. There are 24 distinct displacements `d(i) - s(i)`.

A term takes the complete source masks for some of those displacement classes. It multiplies the masked input by a constant with one set bit per selected displacement, using fixed shifts before and after multiplication to accommodate negative displacements. It retains only the destination bits for its classes. The exact-cover model assigns each complete displacement class to one term and combines the disjoint term outputs with OR. A term is admitted only if every partial-product position is distinct, including positions masked away or truncated, and every desired output position receives only its intended source bit.

For a term whose lowest source bit is `first`, a right shift by `first` is the largest uniform shift that preserves the entire masked input. The smallest common output shift that keeps all multiplier exponents nonnegative is `bias = max(0, -min(displacements) - first)`. Multiplication uses exponents `delta + first + bias`. Desired positions in the product then land at `d(i) + bias`, all of which must be below 256. Smaller input shifts or larger output shifts cannot improve that fit. The collision and destination tests use positions before adding the common bias, so their outcomes are independent of that shift.

## Exhaustive result

There are 2,456 legal nonempty terms, and the largest covers six displacement classes. No partition into at most five terms exists. The search enumerates every legal term because adding classes cannot remove a partial-product collision, undo a misrouted selected bit, or reduce the maximum biased destination. The cover search chooses any remaining class and tries every eligible term containing it. A six-term partition provided by the search is checked against every input basis bit. With distinct partial-product positions, ordinary multiplication introduces no carries, so agreement on the basis bits establishes agreement on every 18-byte input block in this model.

The bound explains a cost of targeting the final layout in a single gather stage. [PR #104](https://github.com/MuncleUscles/pq-ratchets/pull/104) instead arranges two 72-bit groups before its multiplication stage and byte-swaps the intermediate result. [PR #261](https://github.com/MuncleUscles/pq-ratchets/pull/261) examines cyclic multiplication modulo `2^246 - 1`. [PR #337](https://github.com/MuncleUscles/pq-ratchets/pull/337) studies schedule size and gas for the existing paired gather. This result concerns the number of multiplication terms for a different gather model. It leaves open partial-product overlaps above the EVM word, splits within a displacement class, intermediate permutations and cyclic gathers. It provides no whole-runtime gas bound or new ratchet rung.

The source layout comes from the pinned [ZKNox reference](https://github.com/ZKNoxHQ/ETHDILITHIUM/blob/f9f4fe1d84e68304b425e054c273c276fe44ba11/src/ZKNOX_dilithium_utils.sol) and its [ratchet adapter](https://github.com/MuncleUscles/pq-ratchets/blob/main/baselines/ethdilithium-bitunpack-evm/Reference.sol).

## Reproduce

Run the code below with Python 3.12 or later. It uses only the standard library.

```python
from collections import defaultdict
from functools import cache

groups = defaultdict(list)
for bit in range(144):
    source = (17 - bit // 8) * 8 + bit % 8
    output = (bit // 18) * 32 + bit % 18
    groups[output - source].append((source, output))
deltas = sorted(groups)

def layout(indices):
    shifts = [deltas[i] for i in indices]
    rows = [row for shift in shifts for row in groups[shift]]
    first = min(source for source, _ in rows)
    bias = max(0, -min(shifts) - first)
    destinations = {output for _, output in rows}
    if max(destinations) + bias >= 256:
        return None
    occupied = set()
    for shift in shifts:
        for source, output in rows:
            position = source + shift
            if position in occupied or (position in destinations and position != output):
                return None
            occupied.add(position)
    source_mask = sum(1 << source for source, _ in rows)
    product_constant = sum(1 << (shift + first + bias) for shift in shifts)
    destination_mask = sum(1 << output for output in destinations)
    return source_mask, first, product_constant, bias, destination_mask

options = [[] for _ in deltas]

def enumerate_terms(indices=(), start=0):
    for index in range(start, len(deltas)):
        child = (*indices, index)
        if layout(child) is None:
            continue
        term = sum(1 << i for i in child)
        for i in child:
            options[i].append(term)
        enumerate_terms(child, index + 1)

enumerate_terms()
terms = {term for choices in options for term in choices}
largest = max(map(int.bit_count, terms))
assert (len(deltas), len(terms), largest) == (24, 2456, 6)

@cache
def cover(remaining, slots):
    if not remaining:
        return ()
    if not slots or remaining.bit_count() > slots * largest:
        return None
    viable = [
        [term for term in choices if term & remaining == term]
        for index, choices in enumerate(options)
        if remaining >> index & 1
    ]
    # Every selected term can be charged to a distinct class it covers.
    maxima = sorted(max(map(int.bit_count, choices)) for choices in viable)
    if sum(maxima[-slots:]) < remaining.bit_count():
        return None
    for term in sorted(min(viable, key=len), key=int.bit_count, reverse=True):
        tail = cover(remaining ^ term, slots - 1)
        if tail is not None:
            return (term, *tail)
    return None

full = (1 << len(deltas)) - 1
assert cover(full, 5) is None
witness = cover(full, 6)
assert witness is not None and len(witness) == 6
schedule = [
    layout([i for i in range(len(deltas)) if term >> i & 1])
    for term in witness
]

def gather(word):
    output = 0
    for mask, first, constant, bias, destination_mask in schedule:
        product = (((word & mask) >> first) * constant) & ((1 << 256) - 1)
        output |= (product >> bias) & destination_mask
    return output

for bit in range(144):
    source = (17 - bit // 8) * 8 + bit % 8
    output = (bit // 18) * 32 + bit % 18
    assert gather(1 << source) == 1 << output
assert gather((1 << 144) - 1) == sum(0x3ffff << (32 * i) for i in range(8))
print("24 displacement classes, 2456 legal terms, exact minimum 6")
```
