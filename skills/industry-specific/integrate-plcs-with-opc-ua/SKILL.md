---
name: integrate-plcs-with-opc-ua
description: Collect PLC and SCADA data over OPC UA subscriptions with correct sampling, queues, quality codes and certificates. Use when values are missing between samples, the client gets BadSecurityChecksFailed or BadTooManyMonitoredItems, data freezes after a network drop, or node IDs break after a PLC download. Not for control logic; see program-iec-61131-plcs. Not for network defence; see secure-industrial-control-systems.
license: MIT
metadata:
  subcategory: industrial
  technologies: opc ua, python, asyncua
  stage: implement
  level: senior
  environment: industrial network
  tools: uaexpert, asyncua
  outputs: subscription client, tag map, quality handling, gap detection
  related: program-iec-61131-plcs, secure-industrial-control-systems, connect-devices-with-mqtt, store-time-series-with-timescaledb, build-predictive-maintenance
  version: '1.0'
  provenance: original
---

# Integrate PLCs with OPC UA

End state: every stored value has source timestamp and quality, losses are visible, and a dropped link heals without a person.

## Discover

- Ask the control engineer for the PLC's scan time, the maximum number of sessions and monitored items, and which tags may be read. Entry-level PLC servers have small limits.
- Browse with a generic client before writing code. Note the namespace URI, not only its index.

## Workflow

1. **Resolve namespaces by URI at connection.** The index in `ns=3;s=Tank1.Level` can change after a server restart or project download.
2. **Set the three rates deliberately:** the PLC update cycle, the sampling interval per item, and the publishing interval of the subscription. If sampling is quicker than publishing, set the queue to at least publishing ÷ sampling, plus margin.

   ```python
   import asyncio
   from asyncua import Client, ua

   class Handler:
       def datachange_notification(self, node, val, data):
           dv = data.monitored_item.Value
           lost = dv.StatusCode.value & 0x480 == 0x480   # overflow info bit
           print(node.nodeid, val, dv.StatusCode.name, dv.SourceTimestamp, lost)

   async def main():
       async with Client("opc.tcp://PLC_HOST:4840", auto_reconnect=True) as client:
           idx = await client.get_namespace_index("urn:plant:line1")
           node = client.get_node(ua.NodeId("Tank1.Level", idx))
           sub = await client.create_subscription(500, Handler())
           await sub.subscribe_data_change(node, queuesize=20, sampling_interval=50)
           await asyncio.Event().wait()

   asyncio.run(main())
   ```

   This is asyncua 3.x. There `auto_reconnect` defaults to `False` and `queuesize` to 0, which leaves you with only the latest value per publish. Version 3 changed many signatures from 1.x.
3. **Read back the revised values.** The server may alter sampling interval and queue size without raising an error.
4. **Store the source timestamp, server timestamp and status code.** Discard nothing: a `Bad` or `Uncertain` row is information.
5. **Secure the session:** SignAndEncrypt with `Basic256Sha256` or a newer policy, and exchange certificates. The client's certificate lands in the server's rejected folder at first; someone must trust it. The certificate's application URI must match the client's.
6. **On reconnect, mark the gap.** Values changed during the outage are gone unless the server offers historical access. Backfill from there, or record an explicit gap.

## Decisions

- **Subscription or polling:** subscribe by default. Poll with registered reads only for servers with broken subscriptions.
- **Deadband:** apply an absolute deadband in the server for noisy analog values. Skip it where you need an audit of small changes, such as energy counters.
- **Fast events** (under the PLC server's sampling limit): have the PLC program latch, count or buffer them. No client setting can recover a pulse shorter than the scan.
- **Redistribution to many consumers:** one gateway client publishes to a broker. Ten applications connecting directly exhaust sessions.

## Pitfalls

- With the default trigger, a repeated identical value produces no notification. A constant reading and a dead sensor look the same, so add a heartbeat counter tag from the PLC.
- Not every server sets the overflow bit. Detect loss independently using a sequence counter.
- A PLC clock drifting by minutes makes source timestamps misleading. Monitor its difference from server time.
- `BadSecurityChecksFailed` hides the reason deliberately. Read the server's log: untrusted certificate, wrong clock or mismatched URI.
- Writing from IT software into a running process bypasses operator interlocks. Default to read-only accounts.

## Verify

- Write a ramp in a test tag at the sampling rate and check for missing steps downstream.
- Pull the cable for two minutes: the client resumes by itself, and the gap is flagged.
- Download the PLC project again and confirm that tags still resolve.
- Compare item counts and CPU load on the PLC before and after connecting. Its scan time must not grow.

## References

- [OPC UA Part 4, MonitoredItem model](https://reference.opcfoundation.org/Core/Part4/v105/docs/5.13.1)
- [OPC UA Part 4, monitoring filters](https://reference.opcfoundation.org/Core/Part4/v105/docs/7.22)
- [asyncua project](https://github.com/FreeOpcUa/opcua-asyncio)
