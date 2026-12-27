---
name: secure-solidity-contracts
description: Review and harden Solidity contracts against reentrancy, oracle manipulation, broken access control, unsafe upgrades and token quirks before deployment. Use when a contract holds user funds, before an external audit, when Slither reports findings you cannot rank, or when code calls untrusted addresses, reads a spot price or sits behind a proxy. Not for building the test suite itself; see test-smart-contracts-with-foundry.
license: MIT
metadata:
  subcategory: blockchain
  technologies: solidity, evm, openzeppelin
  stage: test
  level: senior
  environment: ethereum and evm chains
  tools: slither, foundry
  outputs: threat list, fixed contracts, exploit regression tests
  related: test-smart-contracts-with-foundry, optimize-evm-gas-usage, threat-model-with-stride, model-protocols-with-tla-plus
  version: '1.0'
  provenance: original
---

# Secure Solidity contracts

End state: every external entry point has a stated caller, a stated trust assumption and a test showing the obvious theft fails. This reduces risk; it does not replace an independent audit for contracts holding meaningful value.

## Workflow

1. **List what can move value.** `slither . --print entry-points` lists state-changing functions. For each, write who may call it, what it can move and which external contracts it touches.
2. **Run `slither .` and rank by reachability.** Start with `reentrancy-eth`, `arbitrary-send-eth`, `unprotected-upgrade`, `uninitialized-state` and `controlled-delegatecall`. Suppress a false positive inline with a reason instead of disabling the detector.
3. **Order every function as checks, effects, interactions**, then add a reentrancy guard. The guard is per contract: it does not stop reentry into a sibling contract, or a third party reading your half-updated `view` function (read-only reentrancy).
4. **Treat prices as attacker-controlled.** An AMM spot price or `balanceOf(pool)` can be moved within one transaction with a flash loan. For feeds, check the timestamp against that feed's heartbeat, and the sequencer uptime feed on L2s.
5. **Check share accounting.** An empty ERC-4626 vault lets the first depositor donate assets so that the next deposit rounds to zero shares. Use virtual shares (OpenZeppelin 4.9 and later) or seed the vault at deployment. Round against the user in all four conversions.
6. **Review the upgrade path.** Call `_disableInitializers()` in the implementation's constructor, compare storage layouts between versions, and place upgrade rights behind a timelock and a multisig.
7. **Write each finding as a failing exploit test**, then fix it.

## Decisions

| Need | Use | Because |
|---|---|---|
| Send ETH | `call` with a checked return value | `transfer` forwards 2,300 gas and breaks for smart-contract wallets |
| Pay many users | Pull payments | One reverting recipient blocks a push loop |
| ERC-20 transfer | `SafeERC20`, measuring the balance before and after | USDT returns no value; fee-on-transfer tokens deliver less than requested |
| Signature authorisation | EIP-712 with nonce, deadline, chain ID and contract address | Any missing field permits replay |

## Pitfalls

- **`msg.sender == tx.origin` no longer proves a caller has no code.** EIP-7702 lets an ordinary account delegate to contract code. `extcodesize == 0` is also true during a constructor.
- `ecrecover` returns the zero address for an invalid signature, which matches an unset owner variable.
- Checked arithmetic since 0.8 does not cover explicit casts: `uint128(x)` truncates silently. Use `SafeCast`.
- `selfdestruct` or pre-funding an address can force ETH into a contract, so `address(this).balance == total` can be broken on purpose.
- `private` storage is readable by anyone. Commit-reveal needs a salt, or small values are brute-forced.
- `delegatecall` into a library with different storage order overwrites your owner slot without reverting.
- Solidity 0.9 removes virtual modifiers. An inherited access modifier that children override needs restructuring, so recheck authorisation after that migration.

## Verify

- Each privileged function has a test calling it from an unprivileged address and expecting a revert with the specific error.
- A malicious receiver contract that re-enters every external function during its callback gains nothing.
- Invariant tests hold for solvency (assets at least equal liabilities) with donation and flash-loan handlers enabled.
- `forge inspect CONTRACT storageLayout` for old and new implementations differs only by appended variables.
- The deployed bytecode matches the audited commit, and the owner is the multisig rather than the deployer key.

## References

- [Solidity security considerations](https://docs.soliditylang.org/en/latest/security-considerations.html)
- [Slither detector documentation](https://github.com/crytic/slither/wiki/Detector-Documentation)
- [OpenZeppelin on ERC-4626 inflation attacks](https://docs.openzeppelin.com/contracts/5.x/erc4626)
- [EIP-7702](https://eips.ethereum.org/EIPS/eip-7702)
