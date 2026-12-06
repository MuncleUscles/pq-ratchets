# Four WHIR dot products in one EVM word

In the enrolled eight-point WHIR fold, multiplying by a fixed extension element is a five-by-five matrix operation over the field of order p = 2,130,706,433. PR #7 keeps shifted challenge columns on the EVM stack. Here four rows share one accumulator and five scalar-by-word multiplications. Each result is read out by a shift and a mask. The fifth row is computed separately. This note gives the range certificate needed to make signed packing work even when an individual EVM multiply wraps.

## Construction

Write h = (p-1)/2 and center each field residue in [-h,h]. For the pair (L,R), let d[j] be the centered residue of R[j]-L[j]. Starting with the challenge alpha, form the five columns v[j] representing X^j alpha in the basis 1,X,...,X^4. The recurrence, from X^5 = 1-X^2, maps (a,b,c,d,e) to (e,a,b-e,c,d). Center every entry of the resulting columns. For row i the integer sum s[i] = sum_j d[j] v[j][i] therefore represents the field product coordinate, and |s[i]| <= U = 5h^2.

Set Q = 2^64 and B = p ceil(U/p). For column j form the EVM word W[j] = sum_{i=0}^3 v[j][i] Q^i modulo 2^256. Construct this as a signed polynomial sum. Concatenating the low 64 bits of each negative coefficient would insert spurious carries into its neighbor. Encode each signed scalar d[j] modulo 2^256 as well. Initialize the accumulator to B(1+Q+Q^2+Q^3) and add d[j] W[j] for j = 0,...,4, with ordinary wrapping EVM arithmetic.

By distributivity modulo Q^4 the result is congruent to sum_i (B+s[i]) Q^i. Every digit is nonnegative because B >= U. Its upper bound B+U is at most 2U+p-1, which is below Q for this p. The resulting integer is already in [0,Q^4), so it is the exact unsigned EVM word. Intermediate carries and wraparound require no repair. Extract digit i, add L[i] and reduce modulo p. Since p divides B, this directly gives the folded coordinate. Re-center inputs for each subsequent fold before applying the same bound. This construction uses canonicalization and does not inherit the gas advantages of PR #7's lazy reduction automatically.

## Why a 63-bit lane fails

Row 1 (zero-indexed) of the five columns is a permutation of the five initial challenge coefficients: a1,a0,a4,a3,a2. Choose all five equal to h. Set L=0 and take all R coordinates equal to h or all equal to p-h. Then the centered dot product in that row attains +U or -U respectively. Any single input-independent bias admitting both digits in [0,2^w) requires 2^w >= 2U+1. Here 2^63 < 2U+1 < 2^64. Thus 64 is the exact common lane width for this four-row, fixed-bias encoding with independently extractable unsigned digits. The witnesses concern the arithmetic domain of the multiplication routine. They assume no ability to find a Fiat-Shamir transcript with a chosen digest. This result places no barrier on other encodings, on width with extra carry information or on whole-verifier gas.

## Reproduce

Run the following with Python 3. The reference performs ordinary polynomial convolution and reduces from degree eight down to degree five. The packed calculation wraps each accumulation to 256 bits and handles row four separately. The two endpoint cases exercise the claimed bound. The seeded cases also check that reduced coordinates can feed the next round.

```python
from random import Random

p = 2130706433
h = (p - 1) // 2
U = 5 * h**2
Q = 1 << 64
B = ((U + p - 1) // p) * p
word_mask = Q**4 - 1
assert (1 << 63) < 2*U + 1 and U <= B < B + U < Q and B % p == 0

def center(x):
    return (x + h) % p - h

def reference(a, left, right):
    t = [0] * 9
    for i in range(5):
        for j in range(5):
            t[i+j] += a[i] * (right[j] - left[j])
    for k in range(8, 4, -1):
        t[k-5] += t[k]
        t[k-3] -= t[k]
    return [(x+y) % p for x, y in zip(t, left)]

def packed(a, left, right):
    acc = B * sum(Q**i for i in range(4))
    last = 0
    v = list(map(center, a))
    for x, y in zip(left, right):
        delta = center(y-x)
        column = sum(v[i] * Q**i for i in range(4)) & word_mask
        acc = (acc + (delta & word_mask) * column) & word_mask
        last += delta * v[4]
        v = [v[4], v[0], center(v[1]-v[4]), v[2], v[3]]
    digits = [(acc >> (64*i)) % Q for i in range(4)]
    return [(x+y) % p for x, y in zip(digits+[last], left)], digits

for r, bound in [(h, U), (p-h, -U)]:
    a, left, right = [h]*5, [0]*5, [r]*5
    result, digits = packed(a, left, right)
    assert digits[1] == B + bound and result == reference(a, left, right)

random = Random(7623)
def vector():
    return [random.randrange(p) for _ in range(5)]

for trial in range(1024):
    layer = [vector() for _ in range(8)]
    while len(layer) > 1:
        a = vector()
        pairs = list(zip(layer[::2], layer[1::2]))
        layer = [packed(a, x, y)[0] for x, y in pairs]
        assert layer == [reference(a, x, y) for x, y in pairs]
print("2 tight endpoints and 7168 fold pairs passed")
```

The formal range argument covers all field inputs. The executable check exercises an arithmetic kernel. Packing costs, bytecode equivalence, gas and a frontier improvement require separate verification.
