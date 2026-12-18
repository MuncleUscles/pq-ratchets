# Multi-Kernel Gas Sensitivity, Floor Saturation Regimes, and Batch Amortization in Epoch 2 ML-DSA-44 (`pq-ratchets`)

## 1. System Parameters and Exact Kernel Cost Structure
Under Epoch 2 (`ZKNoxHQ/ETHDILITHIUM @ f85ca80c`, `solc 0.8.37+commit.f401782d`, `--evm-version prague`), a single ML-DSA-44 signature verification invokes three packed EVM kernels with asymmetric call multiplicities $c_k$, baseline gas $b_k$, minimum optimization step $s_k$, and a hard per-call gas floor $f = 6,000$:

| Kernel | Role in ML-DSA-44 | Calls / Sig ($c_k$) | Baseline Gas ($b_k$) | Min Step ($s_k$) | Hard Floor ($f$) | Headroom ($b_k - f$) | Max Full Steps $\lfloor(b_k - f)/s_k\rfloor$ |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `nttFw` | Forward NTT (`mldsa-nttfw256-packed-evm`) | 5 | 48,810 | 490 | 6,000 | 42,810 | 87 (rem: 175) |
| `nttInv` | Inverse NTT (`mldsa-nttinv256-packed-evm`) | 4 | 52,828 | 530 | 6,000 | 46,828 | 88 (rem: 188) |
| `unpackZ` | `z` decoder + norm check (`mldsa-unpackz256-packed-evm`) | 1 | 76,592 | 770 | 6,000 | 70,592 | 91 (rem: 522) |

### Per-Signature Baseline, Floor, and Maximum Reducible Kernel Gas
- **Baseline kernel gas per signature:**
  $$G_0 = \sum_{k} c_k b_k = 5(48,810) + 4(52,828) + 1(76,592) = 244,050 + 211,312 + 76,592 = 531,954\text{ gas}$$
- **Hard floor kernel gas per signature** (assuming every kernel invocation is bounded below by $f = 6,000$):
  $$G_{\text{floor}} = f \sum_{k} c_k = 6,000 \times (5 + 4 + 1) = 60,000\text{ gas}$$
- **Total theoretical reducible kernel gas per signature:**
  $$\Delta G_{\max} = G_0 - G_{\text{floor}} = 531,954 - 60,000 = 471,954\text{ gas}\quad (88.72\%\text{ of }G_0)$$

---

## 2. Marginal Sensitivity and Structural Trade-Offs Across Kernels
Let $m_k \in \mathbb{Z}_{\ge 0}$ denote the number of discrete step reductions of size $s_k$ applied to kernel $k$ (subject to $b_k - m_k s_k \ge f$). The **per-signature marginal gas reduction** per unit step $\Delta m_k = 1$ is:

$$\frac{\partial G_{\text{sig}}}{\partial m_k} = -c_k s_k$$

Evaluating a single step across each kernel:
1. **`nttFw`:** $c_{\text{fw}} s_{\text{fw}} = 5 \times 490 = 2,450\text{ gas/sig}$ (highest first-rung per-signature leverage due to $5\times$ call frequency).
2. **`nttInv`:** $c_{\text{inv}} s_{\text{inv}} = 4 \times 530 = 2,120\text{ gas/sig}$ ($4\times$ call frequency; $86.53\%$ of `nttFw` single-step per-sig impact).
3. **`unpackZ`:** $c_{\text{uz}} s_{\text{uz}} = 1 \times 770 = 770\text{ gas/sig}$ ($1\times$ call frequency, yet highest single-call baseline `76,592`, largest single-call step `770`, and largest single-call headroom `70,592`).

### Relative Efficiency per Unit of Baseline Gas
Normalizing single-step savings by baseline cost per call highlights where optimization density is highest:
- `nttFw`: $490 / 48,810 \approx 1.0039\%$ per step (`2,450` gas/sig across 5 calls).
- `nttInv`: $530 / 52,828 \approx 1.0033\%$ per step (`2,120` gas/sig across 4 calls).
- `unpackZ`: $770 / 76,592 \approx 1.0053\%$ per step (`770` gas/sig across 1 call).

### Regime Shift Near Floor Saturation
- In **Regime I (Early/Moderate Rungs)**, multiplicity dominates: advancing `nttFw` and `nttInv` yields `2,450` and `2,120` gas/sig per step, whereas a full simultaneous 1-step advance across all three kernels yields:
  $$\Delta g_{\text{all},1} = 2,450 + 2,120 + 770 = 5,340\text{ gas/sig}$$
  and 5 simultaneous steps across all three kernels yield $5 \times 5,340 = 26,700\text{ gas/sig}$ (`505,254` gas/sig remaining).
- In **Regime II (Deep Optimization / Floor Saturation)**, `nttFw` has the smallest per-call headroom (`42,810` gas vs. `46,828` for `nttInv` and `70,592` for `unpackZ`). Once `nttFw` approaches its `6,000` floor, additional per-signature reduction must rely more heavily on `nttInv` and `unpackZ`, where each call carries a larger absolute gas burden (`52,828` and `76,592` baseline).

---

## 3. Batch Amortization and Gas-Budget Scaling in Ratchet Protocols
In `pq-ratchets` verification workflows where a batch of $N$ signatures (or ratchet transitions) is verified under a target kernel gas budget $B_{\text{kernel}}$:

$$G_{\text{batch}}(N) = N \cdot \left(G_0 - \sum_{k} m_k c_k s_k\right), \qquad N_{\max}(B_{\text{kernel}}) = \left\lfloor \frac{B_{\text{kernel}}}{G_{\text{sig}}} \right\rfloor$$

| Batch Size ($N$) | Baseline Kernel Gas ($G_0 N$) | After 1 `nttFw` Step ($529,504 N$) | After 5 Steps All Kernels ($505,254 N$) | Cumulative Saved (5 Steps All) | Theoretical Floor Bound ($60,000 N$) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| **1** | 531,954 | 529,504 | 505,254 | 26,700 | 60,000 |
| **10** | 5,319,540 | 5,295,040 | 5,052,540 | 267,000 | 600,000 |
| **50** | 26,597,700 | 26,475,200 | 25,262,700 | 1,335,000 | 3,000,000 |
| **100** | 53,195,400 | 52,950,400 | 50,525,400 | 2,670,000 | 6,000,000 |

### Capacity Gain Under a Fixed Kernel Gas Budget
Suppose a batched verifier allocates a fixed kernel gas budget of $B_{\text{kernel}} = 30,000,000$ gas:
- At baseline ($G_0 = 531,954$): $\lfloor 30,000,000 / 531,954 \rfloor = 56$ signatures.
- After 5 steps across all three kernels ($G_{\text{sig}} = 505,254$): $\lfloor 30,000,000 / 505,254 \rfloor = 59$ signatures (+3 signatures in-batch without raising the gas cap).
- Near the theoretical kernel floor ($G_{\text{floor}} = 60,000$): up to $500$ signatures per identical kernel gas budget.

---

## 4. Engineering Takeaways for `pq-ratchets`
1. **Prioritize high-multiplicity kernels early:** `nttFw` ($5\times$) and `nttInv` ($4\times$) offer the steepest initial per-signature gas drop per optimization step (`2,450` and `2,120` gas/sig).
2. **Account for floor clamping early in multi-rung planning:** because each kernel call cannot drop below `6,000` gas, models that ignore per-call floors overestimate long-horizon savings once kernels reach saturation.
3. **Evaluate batch windows against fixed budgets:** in batched ML-DSA-44 ratchet verification, even `26,700` gas/sig saved over 5 multi-kernel steps frees `2,670,000` gas across a 100-signature batch for outer verifier logic, ratchet state transitions, and calldata overhead.
