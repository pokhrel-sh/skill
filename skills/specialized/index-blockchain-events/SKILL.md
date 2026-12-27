---
name: index-blockchain-events
description: Build an indexer that turns EVM logs into queryable tables and stays correct through reorgs, RPC limits and contract upgrades. Use when balances in the database drift from the chain, eth_getLogs fails with a range or result limit, events disappear after a reorg, or backfills take days. Not for general change capture from a database; see capture-database-changes-with-debezium.
license: MIT
metadata:
  subcategory: blockchain
  technologies: ethereum, json-rpc, postgresql
  stage: implement
  level: senior
  environment: backend service
  tools: json-rpc client, sql client
  outputs: indexer service, reorg-safe schema, reconciliation job
  related: secure-solidity-contracts, build-idempotent-message-consumers, capture-database-changes-with-debezium, optimize-evm-gas-usage
  version: '1.0'
  provenance: original
---

# Index blockchain events

End state: tables that can be rebuilt from any block, that undo orphaned blocks automatically, and whose derived balances match an on-chain call at the same block.

## Workflow

1. **Store blocks as well as events.** Keep `(number, hash, parent_hash)` for each processed block. That chain of hashes is the only reliable reorg detector.
2. **Key events by `(chain_id, block_hash, log_index)`**, and store the block number and transaction hash as ordinary columns. Keying by transaction hash alone collides when a transaction is re-mined in another block with different log positions.
3. **Process a block in one database transaction**: compare its `parent_hash` with the stored tip, insert the block, insert the events, apply derived changes, move the cursor.
4. **On mismatch, walk back** to the common ancestor, reverse derived state for the orphaned blocks, then continue. Derive balances from signed deltas so that reversal is a delete plus a subtraction, not a recomputation from genesis.
5. **Query by block hash near the tip.** `eth_getLogs` accepts `blockHash` in place of a range, which removes the race where a load-balanced provider answers from a node on another fork, or one that has not yet seen the block.
6. **Backfill with adaptive ranges**: start at 2,000 blocks, halve on a limit error or timeout, grow slowly on success. Providers cap either range or result count, and the limits differ between them.
7. **Expose finality**: tag rows `latest`, `safe` or `finalized` by comparing with those block tags, and let each consumer choose.

## Decisions

| Situation | Approach |
|---|---|
| A handful of contracts, simple entities | A framework with built-in reorg handling, such as The Graph or Ponder |
| Full history of a busy chain | Read from your own node's data or a bulk dataset; JSON-RPC backfill is the bottleneck |
| Crediting deposits | Act only on `finalized`; on Ethereum that is typically about 13 to 15 minutes behind |
| Internal ETH transfers needed | Traces, because plain ETH moves emit no log |

## Pitfalls

- **An empty result is not proof of no events.** Some providers return `[]` for blocks they have not yet indexed. Cross-check the block's `logsBloom`: if the bloom matches your address and topic but no logs came back, retry later.
- Indexed `string`, `bytes` and array parameters are stored as a keccak hash. The original value cannot be recovered from the topic.
- ERC-20 and ERC-721 `Transfer` share a topic hash. They differ in topic count: three versus four.
- Rebasing and fee-on-transfer tokens change balances without matching `Transfer` amounts, so summing events is wrong by design.
- WebSocket subscriptions drop events across reconnects. Use them as a wake-up signal and always fetch from the stored cursor.
- `uint256` overflows `bigint`. Use `numeric(78,0)`.
- Factory-created contracts need their address registered and events re-read from the creation block, since the first events often occur in the same transaction.

## Verify

- Replay a reorg on a local Anvil node by snapshotting, mining, reverting and mining different transactions. Derived tables equal a fresh index of the final chain.
- Kill the process mid-block and restart. Row counts and checksums are unchanged.
- An hourly job samples accounts and compares the derived balance with `balanceOf` called at the indexer's own block, not at `latest`.
- Alert on blocks behind head, and separately on reorg depth.

## References

- [Ethereum JSON-RPC API](https://ethereum.org/en/developers/docs/apis/json-rpc/)
- [EIP-234, getLogs by block hash](https://eips.ethereum.org/EIPS/eip-234)
- [Solidity events and indexed parameters](https://docs.soliditylang.org/en/latest/abi-spec.html#events)
