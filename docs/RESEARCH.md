# Research record — 2026-12-06

## Observations and uncertainty

The server originally ran two P100s with 96GB. During the upgrade, A1/A2 were initially missing, then all 128GB appeared after handling the RAM. Later B1/B2 were missing after reinstallation; all 128GB was subsequently reported working with the GTX 950. Missing channels and PCIe allocation are separate issues; this setting does not fix RAM seating or guarantee memory stability.

After replacing the display GPU with P100s the owner reported startup/restart/stall and no successful boot. Clearing CMOS restored boot with the display GPU. The owner recalled using the hidden setting command previously. Shell history identified `sudo python3 ~/bios-research/codex-f23-4g-test.py apply`.

The supplied historical script checked board_name X99-SLI-CF, BIOS F23, exact variable hashes, length/attributes, and changed only Setup payload offset 0x496 from 0 to 1. Earlier research found Above 4G Decoding and SR-IOV strings in extracted firmware, using UEFITool/UEFIExtract and IFRExtractor-RS. A Setup PE32 path contained `29 Setup/0 PE32 image section/body.bin`. The exact IFR statement tying offset 0x496 to the setting was not supplied in this session. Recover that artifact before porting to another firmware. Finding a string alone does not establish a variable offset or prove the PCI resource allocator honors it.

## Variable contract

GUID: `ec87d643-eba4-4bb5-a1e5-3f3e36b20da9`.

| Variable | Total file size | Attribute prefix |
|---|---:|---|
| Setup | 1264 bytes | 07 00 00 00 |
| IntelSetup | 6097 bytes | 07 00 00 00 |

The four-byte efivarfs attributes prefix is included in file sizes and all SHA256 hashes. The target payload offset is 0x496, hence file index 0x49A. IntelSetup is a read-only companion guard.

| State | Setup SHA256 | IntelSetup SHA256 |
|---|---|---|
| Original disabled baseline | b13c33b15394a4e56b1839c99d87b069d9f66723caa6b6822d392ff5cb37f6d4 | a15fc11159e4c1456f32aaeffbff5174e011eb2cb009d5244165cfc3e8115b81 |
| Post-CMOS disabled (i7-5960X) | bc71b1aa665a988d7ad7ac99eb944fbc886ecd43993ca70a4b406548d87eab8f | 8a2241fdfe3332879987aae3bbfc7493e2064e754953eb2414d2a5757411001b |
| Post-CMOS disabled (E5-2698 v4) | bc71b1aa665a988d7ad7ac99eb944fbc886ecd43993ca70a4b406548d87eab8f | 15886afd354286407e79e5f208735d710d14dbc14d2560c0372797e9989a8af5 |
| Post-CMOS enabled readback | 6bf9954167979fd4708147570ab449db6afd414d59ef349c31eb40c51d576425 | unchanged by write |

Post-CMOS Setup differed from the old disabled backup at payload offsets 0x00B0 (08→00), 0x047E (00→01). IntelSetup differed at 19 offsets: 0x00E3, 0x12C2, 0x12F9, 0x12FA, 0x12FB, 0x12FC, 0x12FF, 0x1304, 0x1305, 0x1307, 0x1308, 0x130A, 0x130B, 0x130D, 0x1311, 0x1312, 0x1317, 0x16F6, 0x16FC. Their meanings are unverified; do not overwrite them with old values.

After the 2026-12-31 CPU change from the i7-5960X (family 6, model 0x3F) to the Xeon E5-2698 v4 (family 6, model 0x4F, stepping 1), Setup remained `bc71b1aa…` with payload 0x496 = 0. IntelSetup changed from `8a2241fd…` to `15886afd…`, differing from the post-CMOS snapshot at exactly one payload offset: 0x179C changed from 0 to 1.

The firmware sets this byte in the `60 Platform` DXE module. After reading IntelSetup into its buffer, it reads CPUID leaf 1 and sets IntelSetup[0x179C] to 1 only when `(CPUID.EAX & 0xFFFF0) == 0x406F0`, which identifies family 6 model 0x4F (Broadwell-EP); otherwise it writes 0. It then writes the IntelSetup variable back. The E5-2698 v4 has CPUID leaf 1 EAX 0x406F1, so it sets the byte to 1; the i7-5960X did not match.

In the Chipset IFR this is hidden Numeric question 0x1382 at VarOffset 0x179C. `SuppressIf EqIdVal QuestionId: 0x1382, Value: 0x0` hides the "Bios Guard Anti-Flash Wearout" checkbox at 0x179B unless it is nonzero. `PlatformEarlyDxe` reads it and, when IntelSetup[0x179C] is 1 and IntelSetup[0x179B] is 0, writes MSR 0x11F = 1 on the BSP and all APs through MP Services. The reviewed `post-cmos-20261231-bdx` profile in `above4g.py` records the E5-2698 v4 pair; for the enabled readback, Setup normalizes to the same post-CMOS value and IntelSetup remains `15886afd…`.

The one-off reapply reused the supplied original module, changed its expected hashes to the exact post-CMOS pair, and used a new backup directory `/home/trav/bios-research/codex-f23-4g-backup-20261206`. Output confirmed only 0x496 changed 0→1 and the enabled readback hash above. No reboot was performed by that command.

**At repository creation, successful P100 boot after this reapply has not been reported.** The setting reset is confirmed; causation for the boot failure is not. The new repository tool has not been run against live firmware. Reuse of the same write approach is not a substitute for hardware validation.

## Further investigation

Keep GTX 950 installed, confirm reboot first, then add one correctly powered/cooled P100 at a time. Compare `lspci -vv` BAR addresses and bridge windows, dmesg allocation failures, and nvidia-smi. If adding P100 fails before OS boot, collect POST behavior while retaining the display GPU. Check firmware headless/CSM/initial-display behavior separately; do not blindly disable CSM without confirming the boot installation supports UEFI. Linux `pci=realloc` cannot fix firmware that fails before loading Linux.

Before publishing portability claims, archive a redistributable text excerpt of the exact F23 IFR question, VarStore name/GUID/ID, offset and option encoding; identify the corresponding firmware image checksum. Neither F23 version string alone nor this board-name check establishes equivalence to every modified or backup BIOS. No other X99 board or firmware version is supported.
