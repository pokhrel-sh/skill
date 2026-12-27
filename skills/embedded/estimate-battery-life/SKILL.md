---
name: estimate-battery-life
description: Estimate battery lifetime from a measured duty cycle and choose a cell that copes with pulses, cold and ageing. Use when picking between CR2032, AA, lithium thionyl chloride or LiPo, when a sales claim such as "10 years" needs checking, when devices die early with charge remaining, or when a radio burst resets a coin-cell device. Not for lowering the current itself; see reduce-embedded-power-consumption.
license: MIT
metadata:
  subcategory: power
  technologies: batteries, power electronics, any
  stage: design
  level: mid
  environment: battery-powered product design
  tools: power profiler, spreadsheet, bench supply
  outputs: charge budget, lifetime range, cell choice
  related: reduce-embedded-power-consumption, build-lorawan-devices, estimate-work-with-ranges-and-risk, quantify-simulation-uncertainty
  version: '1.0'
  provenance: original
---

# Estimate battery life

End state: a lifetime range (typical and worst case) built from measured charge per event, showing which term dominates and which assumption could halve it.

## Workflow

1. **List events as charge, not current.** Integrate each one from a profiler trace: `Q = I_avg * t`. Include wake-up, regulator start, retries and the tail while capacitors recharge.
2. **Convert to a daily budget:**

   ```text
   sleep:   0.008 mA * 24 h                          = 0.19 mAh/day
   uplink:  120 mA * 0.35 s / 3600 * 144 per day     = 1.68 mAh/day
   total                                             = 1.87 mAh/day
   ```

   Here sleep current is about a tenth of the total. Halving it extends life by some 5%; halving the uplink time by about 80%.
3. **Derate the capacity** with separate factors that you can defend: temperature, cut-off voltage, pulse load, self-discharge and tolerance. A 2,400 mAh cell with 70% usable gives 1,680 / 1.87 = 898 days, about 2.5 years, not 3.5.
4. **Check the end-of-life pulse.** Voltage under load is `V_cell - I_pulse * R_internal`, and the resistance rises as the cell empties and cools. A CR2032 starts at 10-20 ohm and can exceed 100 ohm late in life. A 15 mA pulse then loses 1.5 V and the device resets with charge still inside.
5. **Size a reservoir capacitor** if the pulse fails: `C = I * t / dV`. For 40 mA over 5 ms with a 0.2 V droop, 1 mF. Its leakage joins the sleep budget; large electrolytics can leak more than the MCU sleeps.
6. **Report a range**, using bad radio conditions (highest spreading factor, maximum retries) for the worst case.

## Decisions

| Cell | Fits | Watch for |
|---|---|---|
| CR2032, ~220 mAh | peak below roughly 15 mA | rated at about 0.2 mA; pulses cut usable capacity |
| Alkaline AA | mild temperatures, cheap | sloping voltage from 1.5 to 0.9 V; poor below 0 C; leaks |
| Li-FeS2 AA | cold and pulses | higher price; flat curve makes a fuel gauge useless |
| LiSOCl2 | 10-year, microamp loads | passivation causes a voltage dip on the first pulse after long storage; add a capacitor |
| LiPo | rechargeable | protection circuit and gauge current; ageing at high charge and heat |

## Pitfalls

- **Self-discharge sets the ceiling for multi-year claims.** At 1% per year it hardly matters; at the 3% per month of some rechargeable cells it exceeds the load of a sensor drawing 10 uA.
- **Capacity depends on the cut-off voltage.** The datasheet may discharge to 2.0 V while your regulator drops out at 2.7 V. Read the curve at *your* cut-off.
- **Shelf time counts.** Twelve months in a warehouse at ship-mode current comes out of the customer's battery. Measure that state too.
- **Voltage as state of charge** misleads for flat-curve chemistries. Count coulombs in firmware by event, and report the counter.

## Verify

- Run three or more units at 10-50 times the event rate, then scale. Acceleration hides self-discharge and passivation, so say so in the report.
- Power the board from a bench supply through a series resistor equal to the end-of-life internal resistance, at the cut-off voltage. It must transmit without a reset.
- Repeat the discharge at the minimum rated temperature.
- After launch, compare the field coulomb counters with the budget monthly; revise the claim when they differ by over 20%.

## References

- [Panasonic CR2032 datasheet](https://energy.panasonic.com/dam/master/pdf/en/datasheet/lithium/CR2032_Datasheet_EN.pdf)
- [TI SWRA349: coin cells and peak current draw](https://www.ti.com/lit/wp/swra349/swra349.pdf)
