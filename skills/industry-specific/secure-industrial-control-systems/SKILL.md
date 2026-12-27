---
name: secure-industrial-control-systems
description: Protect PLCs, SCADA and other operational technology without interrupting the process, through passive inventory, zones and conduits, controlled remote access and recovery backups. Use when IT wants to scan a plant network, vendors use always-on remote access, PLCs are reachable from the office or the internet, or an OT security plan is needed. Not for office or cloud network design; see segment-networks.
license: MIT
metadata:
  subcategory: industrial
  technologies: opc ua, modbus, any
  stage: operate
  level: senior
  environment: industrial network
  tools: passive network monitoring, firewall
  outputs: asset inventory, zone diagram, remote access path, recovery drill
  related: segment-networks, integrate-plcs-with-opc-ua, program-iec-61131-plcs, threat-model-with-stride, build-security-detection-rules
  version: '1.0'
  provenance: original
---

# Secure industrial control systems

End state: you know each device and flow, nothing outside reaches a controller directly, vendor access is supervised, and a wiped controller can be restored from a tested backup.

Work only on systems you own or are authorised to assess, with the process owner's agreement. In operational technology the priority is people's safety, then process continuity. NIST SP 800-82 Revision 3 is the free US guide. The ISA/IEC 62443 series is the paid international standard. Sector law may be binding: NERC CIP for the North American bulk power system, and Directive (EU) 2022/2555 (NIS2) as transposed nationally. Have a specialist determine applicability.

## Workflow

1. **Inventory passively.** Capture from a switch mirror port or tap and compare with drawings and purchase records. NIST SP 800-82r3 cautions that active scanning may harm OT devices: test any tool offline and use planned downtime. An ordinary port sweep can hang older controllers.
2. **Find what is exposed now.** Check from outside for controller and remote-desktop ports on your public ranges, cellular modems on machines, and dual-homed engineering laptops. Close these first; it takes days, not quarters.
3. **Define zones by consequence** (safety systems, control, supervision, site operations) and list the conduits between them with protocol, direction and reason.
4. **Put a DMZ between office and plant.** No direct sessions cross it: historians replicate outward, files and patches are staged inward. Consider a one-way gateway where only outward data is needed.
5. **Rebuild remote access:** named accounts with multi-factor authentication to a jump host, enabled per session by the operator, recorded, and time-limited.
6. **Back up logic and configuration** for PLCs, drives, HMIs, switches and firewalls. Store offline, with firmware versions and the licensed engineering software required to restore.
7. **Add detection for rare events:** new device, new conversation pair, logic download, mode change to program, and write commands from unusual hosts. OT traffic is repetitive, so allow-list style alerts work far better here than in an office.

## Decisions

- **Patch or compensate:** patch at the next outage if the vendor has approved it and the path is reachable. Otherwise restrict the conduit, disable the service or filter the function code, and record the residual risk with a review date.
- **Protocol without authentication** (Modbus TCP and many others): any host that can connect can write. Network position is the control, so enforce read-only at a protocol-aware firewall.
- **Key switch and PLC protection level:** keep controllers in RUN and set access protection. It costs nothing and blocks remote logic downloads on many models.

## Pitfalls

- Automatic screen or account lockout on an operator station can blind an operator during an upset. Use physical access control and role stations instead.
- An endpoint agent quarantining an HMI executable stops production. Trial it on a spare with the vendor's exclusions.
- Shared vendor passwords on hundreds of machines get published. Rotate at handover, by contract.
- Isolating the plant during an incident may cut dependencies nobody listed, such as DNS, time or licence servers. Rehearse running disconnected.
- A safety instrumented system on the same network and workstation as basic control removes the independence it was designed for.

## Verify

- From an office host, try each controller address and port during an agreed window; all attempts are blocked and logged.
- Restore one PLC and one HMI from backup onto spare hardware, timing it and comparing checksums with the live logic.
- Ask a vendor to connect without operator approval, and confirm that it fails.
- Download a harmless logic change to a test controller; the alert arrives within minutes.

## References

- [NIST SP 800-82 Rev. 3](https://csrc.nist.gov/pubs/sp/800/82/r3/final)
- [ISA/IEC 62443 series overview](https://www.isa.org/standards-and-publications/isa-standards/isa-iec-62443-series-of-standards)
- [CISA industrial control systems](https://www.cisa.gov/topics/industrial-control-systems)
