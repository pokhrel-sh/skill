---
name: store-data-on-flash-with-wear-leveling
description: Store settings, counters and logs in internal or external flash so they survive power loss and last the product's lifetime. Use when choosing between NVS, ZMS, littlefs and raw flash, when settings vanish after a brownout, when STM32 writes fail with PGSERR or an ECC fault, or when a write rate must be checked against endurance. Not for swapping firmware images; see implement-safe-firmware-updates.
license: MIT
metadata:
  subcategory: reliability
  technologies: littlefs, zephyr, esp-idf, stm32, c
  stage: design
  level: mid
  environment: microcontroller firmware
  tools: relay-switched supply, serial console
  outputs: storage layout, endurance calculation, power-loss test
  related: implement-safe-firmware-updates, write-crash-consistent-files, drive-spi-devices, fit-firmware-in-constrained-memory
  version: '1.0'
  provenance: original
---

# Store data on flash with wear leveling

End state: a layout whose calculated life exceeds the product's with margin, where any power cut leaves either the old or the new value and never neither.

## Discover

- From the datasheet: erase unit, minimum program unit, endurance at maximum temperature, and whether a program unit may be written twice. Internal flash is often rated for only 10,000 cycles, external NOR for about 100,000.
- Real write rate per item. "Only when it changes" may mean every sample if the value is noisy.
- Can code run while flash erases? On single-bank parts, the CPU stalls for the full erase, tens of milliseconds up to seconds for a 128 KB sector.

## Workflow

1. **Calculate lifetime first.** For a log-structured store:

   ```text
   life_minutes = sectors * sector_size * endurance / (writes_per_minute * (data + metadata))
   ```

   Example: 4-byte value each minute in Zephyr NVS (8 bytes of metadata), 2 sectors of 1 KB, 20,000 cycles, gives about 6.5 years. Doubling the sectors doubles the life, which is cheaper than any clever encoding.
2. **Pick the store:**

   | Data | Store |
   |---|---|
   | Tens of small key-value settings, erase-type flash | Zephyr NVS, or ESP-IDF NVS |
   | Same, on RRAM or MRAM with no erase step | Zephyr ZMS |
   | Files, logs, blobs that get partly rewritten | littlefs |
   | Files that a PC must read over USB | FAT, with a wear-levelling layer; FAT itself does not tolerate power loss |
   | One counter that increments | bit-clearing or append-only records in two sectors |
   | High-rate data | FRAM, or RAM with a flush on the power-fail interrupt |

3. **Match the program unit.** STM32L4/G4/WB flash writes 8 bytes with ECC, and H7 writes 16 or 32. Programming the same unit twice, even only to clear bits, corrupts the ECC and later reads raise an NMI. Tricks that rely on clearing bits work only on flash without ECC.
4. **Configure littlefs from the chip:** `block_size` is the erase size and `prog_size` the program unit. `block_cycles` between 100 and 1000 enables levelling of metadata; `-1` disables it.
5. **Version the schema.** Store a version key, make readers accept the previous version, and define defaults for missing keys.
6. **Limit writes in the application**: compare before writing, debounce user changes by a few seconds, and batch counters.

## Pitfalls

- **An interrupted erase can read as all `0xFF`** and still be only marginally erased, so data written there fades weeks later. Good libraries mark sectors as cleanly erased; home-made ones rarely do. ESP-IDF offers `CONFIG_NVS_FLASH_VERIFY_ERASE` for weak supplies.
- **Turning on `CONFIG_NVS_DATA_CRC` in Zephyr** makes all existing entries unreadable. Decide it before the first release.
- **ESP-IDF `nvs_set_*` is not durable until `nvs_commit()`** returns `ESP_OK`. The common `ESP_ERR_NVS_NO_FREE_PAGES` handler from the examples erases *all* settings, including calibration. Keep factory data in a separate read-only partition.
- **"Deleted" is not erased.** Old Wi-Fi passwords stay readable in log-structured stores. For ESP-IDF, `NVS_READWRITE_PURGE` or `nvs_purge_all()` overwrites them.
- **Writing at low voltage** corrupts more than the target word. Check the supply before each erase, and size bulk capacitance for the longest one.

## Verify

- Switch power off at random during continuous writes, 1,000 times or more, checking after each boot that all keys hold an old or a new valid value.
- Run an accelerated endurance test on a sacrificial board: write at the maximum rate until failure, and compare with the calculation.
- Fill the store completely, then confirm that updates to existing keys still succeed, or fail with a handled error.
- Use littlefs or the NVS on a RAM-backed emulation for logic tests. It cannot show marginal erases, stalls or ageing.

## References

- [Zephyr NVS and lifetime calculation](https://docs.zephyrproject.org/latest/services/storage/nvs/nvs.html)
- [littlefs design](https://github.com/littlefs-project/littlefs/blob/master/DESIGN.md)
- [ESP-IDF NVS library](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/storage/nvs_flash.html)
