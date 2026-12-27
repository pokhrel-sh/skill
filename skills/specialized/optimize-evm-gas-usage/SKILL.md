---
name: optimize-evm-gas-usage
description: Lower execution, calldata and deployment gas for Solidity contracts using measured storage, packing and compiler changes. Use when users complain about transaction fees, forge gas reports show expensive functions, a deployment exceeds the contract size limit, or a batch call runs out of gas. Not for finding vulnerabilities; see secure-solidity-contracts.
license: MIT
metadata:
  subcategory: blockchain
  technologies: solidity, evm, foundry
  stage: optimize
  level: senior
  environment: ethereum and evm chains
  tools: forge, solc
  outputs: gas snapshot diff, storage layout, optimised contracts
  related: secure-solidity-contracts, test-smart-contracts-with-foundry, index-blockchain-events
  version: '1.0'
  provenance: original
---

# Optimize EVM gas usage

End state: the functions users actually call cost less in a recorded before-and-after snapshot, with identical behaviour under the existing tests.

## Workflow

1. **Weight by calls.** Take real call counts from chain data, multiply by the median from `forge test --gas-report`, and work down that list. An admin function saving 5,000 gas is worthless.
2. **Record a baseline**: `forge snapshot`, then `forge snapshot --diff` after each change. Record the Foundry version too, since several releases changed reported numbers without any contract change.
3. **Remove storage work first.** Storage dominates everything else:

   | Operation | Gas (Osaka rules) |
   |---|---|
   | Cold `SLOAD` | 2,100 |
   | Warm `SLOAD` | 100 |
   | `SSTORE` zero to non-zero | 20,000 plus 2,100 if cold |
   | `SSTORE` non-zero to a different value | 2,900 plus 2,100 if cold |
   | `TSTORE` or `TLOAD` | 100 |
   | Cold account access | 2,600 |

4. **Cache repeated reads in locals and write once at the end**, preserving the checks-effects-interactions order.
5. **Pack fields that are written together** into one slot. Check with `forge inspect CONTRACT storageLayout`. Packing fields used in different transactions adds masking cost without saving a slot access.
6. **Replace storage with events** when no contract reads the data, or with `immutable` and `constant` when it never changes.
7. **Then tune the compiler**: compare `optimizer_runs` and `via_ir` settings with the same snapshot. Higher runs favour execution over code size.

## Decisions

- **Reentrancy guard:** use a transient-storage guard on chains supporting EIP-1153. It replaces a cold storage write.
- **Large claim lists:** a Merkle root and a claimed bitmap cost one storage slot per 256 claimants instead of one each.
- **Many identical contracts:** ERC-1167 minimal proxies reduce deployment to a small stub, at the price of a `delegatecall` on every use.
- **Rollups:** the data-availability fee may exceed execution. Shorten calldata before shaving opcodes, and check that chain's fee formula.
- **Too large to deploy:** split by responsibility or move code to an external library. Lowering `optimizer_runs` is a stopgap that costs every later caller.

## Pitfalls

- Tests that call a function twice inside one non-isolated transaction see warm slots and under-report by thousands of gas. `--gas-report` forces isolation.
- Refunds for clearing storage are capped at one fifth of the gas used, so a function designed around refunds gains less than expected.
- `unchecked` saves around a hundred gas per operation, and the compiler already omits the check on simple loop counters since 0.8.22. Do not remove overflow protection from balances for that.
- A single transaction is capped at 16,777,216 gas by EIP-7825 on chains with the Osaka upgrade, whatever the block limit. Batches sized to the block limit now fail.
- Proposed EIP-8037 raises the price of new state sharply and meters it separately. Before relying on the table above, check which fork the target chain runs and set `evm_version` to match.
- Custom errors reduce deployment size and revert cost, not the success path.

## Verify

- `forge snapshot --check` runs in CI, with an intended change committed as a reviewed snapshot diff.
- Fuzz the old and new implementations side by side on the same inputs and require equal return values, events and storage.
- `forge build --sizes` shows margin below the target chain's code-size limit.
- One transaction on a fork at a recent block, from a fresh account, confirms the saving outside the test harness.

## References

- [Solidity storage layout](https://docs.soliditylang.org/en/latest/internals/layout_in_storage.html)
- [EIP-2929 access costs](https://eips.ethereum.org/EIPS/eip-2929)
- [EIP-7825 transaction gas cap](https://eips.ethereum.org/EIPS/eip-7825)
- [Foundry gas tracking](https://getfoundry.sh/forge/gas-tracking)
