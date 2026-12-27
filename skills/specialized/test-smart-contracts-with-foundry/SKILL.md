---
name: test-smart-contracts-with-foundry
description: Test Solidity with Foundry unit, fuzz, invariant, fork and mutation tests that find real bugs instead of passing vacuously. Use when an invariant campaign passes suspiciously fast, fuzz tests fail with too many rejected inputs, fork tests are flaky, transient storage appears empty between calls, or gas snapshots change after a Foundry upgrade. Not for judging what is exploitable; see secure-solidity-contracts.
license: MIT
metadata:
  subcategory: blockchain
  technologies: foundry, solidity
  stage: test
  level: mid
  environment: ethereum and evm chains
  tools: forge
  outputs: fuzz and invariant suites, handlers, pinned fork tests
  related: secure-solidity-contracts, optimize-evm-gas-usage, write-property-based-tests, fuzz-test-parsers-and-apis
  version: '1.0'
  provenance: original
---

# Test smart contracts with Foundry

End state: properties are exercised by calls that mostly succeed, failures shrink to a short replayable sequence, and a deliberately introduced bug makes the suite fail.

## Discover

Run `forge --version`, because defaults have moved between releases. Since test isolation became the default, each top-level call from a test runs as its own transaction. Transient storage is cleared between calls and accounts become cold again. Tests relying on `TSTORE` across calls need an inline `/// forge-config: default.isolate = false`.

## Workflow

1. **Bound inputs; do not assume them.** `bound(x, min, max)` maps every input to a valid one, whereas `vm.assume` discards. Reserve `assume` for rare exclusions such as `addr != address(0)`.
2. **Put handlers between the fuzzer and the contract.** Pointing a campaign at the raw contract mostly produces reverting calls. A handler picks an actor, bounds amounts to that actor's balance, pranks, calls, and updates ghost totals.

   ```solidity
   function withdraw(uint256 seed, uint256 amt) external {
       address who = actors[seed % actors.length];
       amt = bound(amt, 0, vault.balanceOf(who));
       if (amt == 0) return;
       vm.prank(who);
       vault.withdraw(amt);
       ghostOut += amt;
   }
   ```

3. **Call `targetContract(address(handler))`** in `setUp`. Without it, every contract deployed in `setUp` is fuzzed, including mocks whose `mint` breaks your invariant trivially.
4. **Read the per-selector metrics table** (calls, reverts, discards). A selector with mostly reverts was not tested. Then develop with `fail_on_revert = true`, because the default is `false` and hides broken handlers.
5. **Use `afterInvariant()`** for expensive end-of-run checks, such as everyone withdrawing and the vault emptying.
6. **Pin forks**: `vm.createSelectFork("mainnet", BLOCK)`. An unpinned fork bypasses the RPC cache and changes result every block.
7. **Measure the suite** with `forge test --mutate src/Vault.sol`. Surviving mutants show missing assertions.

## Decisions

| Setting | Default | Change it when |
|---|---|---|
| `fuzz.runs` | 256 | CI: raise through a profile, keep local runs quick |
| `invariant.depth` | 500 | Bugs needing long histories; increase depth before runs |
| `invariant.check_interval` | 1 | Slow invariants; higher values miss a break that later heals |
| `invariant.max_time_delay` | unset | Anything with vesting, auctions or interest, or time never advances |
| `corpus_dir` | unset | Setting it turns on coverage-guided fuzzing |

## Pitfalls

- `vm.prank` applies to the next call only, including an argument expression. In `vault.deposit(token.balanceOf(a))` the prank is consumed by `balanceOf`.
- `vm.expectRevert` on a low-level call inverts the meaning of the returned `success` flag.
- A revert whose reason begins with "skipped" used to skip a fuzz test. From Foundry 1.11 only `vm.skip` does, so older suites may start failing honestly.
- `vm.warp` alone leaves `block.number` unchanged; roll both if the contract uses both. Under `via_ir`, `block.timestamp` may be cached across a warp, so read `vm.getBlockTimestamp()`.
- Persisted counterexamples live in `cache/` and are removed by `forge clean`. Copy the shrunk sequence into a named unit test.

## Verify

- Remove a balance update from the contract. Unit tests may pass; the invariant suite must fail.
- Metrics show every handler selector with a majority of successful calls.
- Two runs with the same `--fuzz-seed` give the same result, and CI prints the seed.
- Fork tests pass offline once the block has been cached.

## References

- [Foundry invariant testing guide](https://getfoundry.sh/guides/invariant-testing)
- [Foundry invariant configuration source](https://github.com/foundry-rs/foundry/blob/master/crates/config/src/invariant.rs)
- [Foundry gas tracking and isolation](https://getfoundry.sh/forge/gas-tracking)
