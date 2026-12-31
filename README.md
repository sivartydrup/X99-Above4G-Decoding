# X99 Above 4G Decoding

Research and a narrowly scoped recovery tool for Trav's Gigabyte GA-X99-SLI rev 1.0, BIOS F23, Ubuntu P100 inference server. This is not a universal X99 patch or firmware flasher.

## Quick recovery on the server

Copy/clone this repository onto the Ubuntu server, then from its directory:

```bash
sudo python3 above4g.py status
sudo python3 above4g.py apply --yes
```

The second command is the almost one-step reapply after a CMOS clear. It accepts only the three reviewed configuration fingerprints. If already enabled in a recognized configuration, it does nothing. It does not reboot or flash firmware. Python 3 standard library and `/usr/bin/chattr` (Ubuntu e2fsprogs) are required; boot Linux in UEFI mode with efivarfs available. Keep a working display GPU and physical access available for recovery.

After successful readback, reboot with the GTX 950 still installed. Confirm Ubuntu boots and all RAM remains visible. Shut down and unplug power before adding one P100 alongside the display GPU; test the second separately. Provide airflow for the passive P100s and use the previously verified P100 power cabling. Then check:

```bash
free -h
lspci -nn | grep -Ei 'VGA|3D|Display'
nvidia-smi
sudo lspci -vv
sudo dmesg | grep -Ei 'BAR|MMIO|bridge window|resource allocation|cannot assign|no space'
```

A stored value of 1 is not proof that firmware allocated suitable PCIe resources or that P100-only/headless boot works. Confirm GPU enumeration, assigned BARs, driver initialization, and an actual inference workload. A P100 has no normal monitor output; test headless boot via SSH, not by expecting HDMI video.

## What the setting does

PCIe devices expose Base Address Registers (BARs) that require CPU address space for memory-mapped I/O (MMIO). Above 4G Decoding allows suitable 64-bit PCIe resources to be placed above the 4 GiB address boundary. P100 accelerator BAR requirements can exceed the available low address window, especially with multiple cards. Consult NVIDIA's product brief for BAR requirements by mode. This is separate from Resizable BAR and from SR-IOV; neither feature is automatically enabled by this tool.

More system RAM is not itself a requirement for Above 4G Decoding: a system with more than 4GB can boot without it. RAM and PCIe MMIO share the physical address map, but RAM capacity and GPU VRAM capacity are not simply added together as a low-MMIO requirement. Missing PCIe resources can cause device initialization failure; a failure to POST is not conclusive proof of this cause.

The option existed in extracted Setup/IFR research but was not exposed in this board's visible BIOS menus. The previous experiment used a hidden UEFI Setup variable byte. Clearing CMOS can reset the setting without changing the flashed firmware.

## Exact target system

| Item | Recorded configuration |
|---|---|
| Motherboard | Gigabyte GA-X99-SLI rev 1.0; Linux board_name `X99-SLI-CF` |
| Chipset/socket | Intel X99 Express; LGA2011-3 |
| Firmware | AMI UEFI DualBIOS, F23; previously reported date 06/07/2017 (date format unverified) |
| CPU | Original: Intel Core i7-5960X, 8 cores / 16 threads; current: Intel Xeon E5-2698 v4, 20 cores / 40 threads; 40 PCIe lanes |
| Memory | 8 x 16GB DDR4 UDIMMs, 128GB installed, about 125GiB usable |
| DIMM ratings | 2 Corsair CMK32GX4M2B3200C16 modules rated 3200; other 6 reported by owner as 2666, exact part numbers unknown |
| Current memory speed | 2133 MT/s; retain defaults while diagnosing GPUs |
| Memory topology | Four channels, two slots per channel |
| GPUs | Target 2 x Tesla P100 PCIe 16GB; GTX 950 used for display and recovery; GTX 1650 also available |
| PSU | NZXT C-Series Gold ATX 3.1 C1200, 1200W |
| OS | Ubuntu Server 24.04 LTS, UEFI boot required for this tool |
| Recorded software | Driver 580.178.04, CUDA toolkit 12.8; historical values, recheck current installation |

Manufacturer board specifications: eight DDR4 sockets, four-channel memory, up to 128GB ordinary system memory (512GB advertised with appropriate RDIMMs; not validation for this CPU/configuration), XMP and memory overclocking, two PCIe x16 electrical slots, two x8 electrical slots, three x1 slots. PCIE_4 shares lanes with PCIE_1; populating it reduces PCIE_1 to x8. The board also provides an M.2 PCIe x2/SATA SSD connector, separate Wi-Fi M.2 connector, SATA Express/SATA, Intel GbE, and Realtek ALC1150 audio. See the manual for lane/storage sharing and CPU-dependent restrictions.

| Firmware slot | Board silkscreen |
|---|---|
| A1 / A2 | DDR4_1_1A / DDR4_2_2A |
| B1 / B2 | DDR4_3_1B / DDR4_4_2B |
| C1 / C2 | DDR4_5_1C / DDR4_6_2C |
| D1 / D2 | DDR4_7_1D / DDR4_8_2D |

## Recovery and safeguards

Every actual write saves both complete variables under a fresh root-only directory in `/var/lib/x99-above4g/`, printed before the write. Never publish these binary backups: they may contain machine-specific firmware settings. Preserve the original historical backups separately.

To undo this tool's change, use the exact backup directory it printed:

```bash
sudo python3 above4g.py rollback --backup /var/lib/x99-above4g/EXACT_DIRECTORY --yes
```

Rollback requires all other Setup bytes and all IntelSetup bytes still match that backup. It refuses broad restoration. Neither action overwrites IntelSetup. Do not use the old experimental script's plain rollback: it targets an earlier machine configuration.

If apply refuses an unknown fingerprint, keep the refusal. Read status, compare with a trusted backup, and revisit the exact F23 IFR/VarStore evidence. Do not simply add the new hash. A future CMOS clear may produce a different profile, so this intentionally cannot guarantee unattended recovery from every future reset.

If a write or readback fails, do not reboot until the variable state is inspected. If POST fails after a successful write, use physical CMOS recovery per the motherboard manual; this resets other settings too. Restore boot/storage settings as appropriate and retain a display GPU during diagnosis. The firmware may reject writes; the tool does not bypass Secure Boot, kernel lockdown, or firmware protections.

## Sources and evidence

- [Gigabyte board specifications](https://www.gigabyte.com/Motherboard/GA-X99-SLI-rev-10/sp)
- [Gigabyte manual: layout p7, memory p16, PCIe population p19](https://download1.gigabyte.com/Files/Manual/mb_manual_ga-x99-sli_e.pdf)
- [Intel i7-5960X specifications](https://www.intel.com/content/www/us/en/products/sku/82930/intel-core-i75960x-processor-extreme-edition-20m-cache-up-to-3-50-ghz/specifications.html)
- [NVIDIA P100 PCIe product brief](https://www.nvidia.com/content/dam/en-zz/Solutions/Data-Center/tesla-product-literature/NV-tesla-p100-pcie-PB-08248-001-v01.pdf)
- [NVIDIA staff advice concerning P100 Above 4G Decoding](https://forums.developer.nvidia.com/t/tesla-p100-on-pc/253728/5)
- [Session evidence, hashes, and outstanding questions](docs/RESEARCH.md)

Manufacturer information and observations are distinguished in the research notes. No binary firmware, extracted IFR artifact, or live efivar backup is included. The offset association comes from the earlier experiment, not a fresh independent IFR verification in this repository.

## Development

```bash
python3 -m unittest discover -s tests -v
```

Tests use synthetic byte arrays only and never access firmware. Linux hardware testing of this new tool remains pending. MIT licensed.
