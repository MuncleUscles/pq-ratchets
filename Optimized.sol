// SPDX-License-Identifier: MIT
pragma solidity ^0.8.25;
contract EthFalconNormalize512Optimized {
    function normalize(uint256[32] calldata, uint256[32] calldata, uint256[32] calldata) external pure returns (bool result) {
        assembly {
            let badReq := 0
            let badS2 := 0
            let normAcc := 0
            let carry := 0x0001000000010000000100000001000000010000000100000001000000010000
            let lanes := 0x0000ffff0000ffff0000ffff0000ffff0000ffff0000ffff0000ffff0000ffff
            for { let off := 0 } lt(off, 1024) { off := add(off, 32) } {
                let w1 := calldataload(add(4, off))
                let w2 := calldataload(add(1028, off))
                let wh := calldataload(add(2052, off))
                for { let p := 0 } lt(p, 2) { p := add(p, 1) } {
                    badReq := or(badReq, or(add(and(w1, lanes), 0x0000cfff0000cfff0000cfff0000cfff0000cfff0000cfff0000cfff0000cfff), add(and(wh, lanes), 0x0000cfff0000cfff0000cfff0000cfff0000cfff0000cfff0000cfff0000cfff)))
                    badS2 := or(badS2, add(and(w2, lanes), 0x0000cfff0000cfff0000cfff0000cfff0000cfff0000cfff0000cfff0000cfff))
                    let d := sub(add(and(wh, lanes), 0x0000300100003001000030010000300100003001000030010000300100003001), and(w1, lanes))
                    let geQ := and(sub(add(d, carry), 0x0000300100003001000030010000300100003001000030010000300100003001), carry)
                    d := sub(d, and(0x0000300100003001000030010000300100003001000030010000300100003001, sub(geQ, shr(16, geQ))))
                    let dHi := and(add(d, 0x0000e7ff0000e7ff0000e7ff0000e7ff0000e7ff0000e7ff0000e7ff0000e7ff), carry)
                    d := xor(and(sub(0x0000300100003001000030010000300100003001000030010000300100003001, d), sub(dHi, shr(16, dHi))), and(d, not(sub(dHi, shr(16, dHi)))))
                    let e2 := and(w2, lanes)
                    let sHi := and(add(e2, 0x0000e7ff0000e7ff0000e7ff0000e7ff0000e7ff0000e7ff0000e7ff0000e7ff), carry)
                    e2 := xor(and(sub(0x0000300100003001000030010000300100003001000030010000300100003001, e2), sub(sHi, shr(16, sHi))), and(e2, not(sub(sHi, shr(16, sHi)))))
                    for { let k := 0 } lt(k, 8) { k := add(k, 1) } {
                        normAcc := add(normAcc, add(mul(and(d, 0xffff), and(d, 0xffff)), mul(and(e2, 0xffff), and(e2, 0xffff))))
                        d := shr(32, d)
                        e2 := shr(32, e2)
                    }
                    w1 := shr(16, w1)
                    w2 := shr(16, w2)
                    wh := shr(16, wh)
                }
            }
            if and(badReq, carry) { revert(0, 0) }
            result := and(iszero(and(badS2, carry)), iszero(gt(normAcc, 34034726)))
        }
    }
}
