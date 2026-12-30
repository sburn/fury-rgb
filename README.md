# fury-rgb

A lightweight, zero-bloat Python CLI tool to control **Kingston FURY Beast / Renegade DDR5 RGB** memory lighting directly over SMBus (`i2c`) on Linux — without needing OpenRGB or full-bus probing.

## Features
- **Safe & targeted I2C access:** Only talks to Kingston FURY RGB controller addresses (`0x60`–`0x67`), avoiding VRM controllers and SPD regions.
- **Built-in retry logic:** Handles wake-up NACK delays typical for Kingston DDR5 microcontrollers on AMD AM5 (`i2c_piix4`) and Intel (`i2c_i801`) chipsets.
- **Auto-detection:** Automatically finds the primary SMBus adapter and populated DIMM RGB addresses (or accepts explicit `--bus` and `--addrs`).
- **10 built-in effects + `off`:** `static`, `prism`, `spectrum`, `slide`, `wind`, `breath`, `comet`, `rain`, `firework`, `flame`.

## Requirements
```bash
sudo apt install -y python3-smbus i2c-tools
sudo modprobe i2c-dev
# On AMD platforms:
sudo modprobe i2c-piix4
# On Intel platforms:
sudo modprobe i2c-i801
```

> **Note for some motherboards:** If `i2cdetect -l` shows no SMBus adapters due to ACPI resource conflicts, add `acpi_enforce_resources=lax` to `GRUB_CMDLINE_LINUX_DEFAULT` in `/etc/default/grub` and run `sudo update-grub`.

## Installation

### Via pipx / pip (Recommended)
```bash
pipx install fury-rgb
# To allow running with sudo:
sudo ln -sf ~/.local/bin/fury-rgb /usr/local/bin/fury-rgb
```

### Standalone script
```bash
sudo install -m 755 fury_rgb.py /usr/local/bin/fury-rgb
```

## Usage
```bash
# Auto-detect bus and DIMMs, turn off LEDs
sudo fury-rgb off

# Warm amber static glow at 40% brightness
sudo fury-rgb static -c 255,110,15 -b 40

# Rainbow prism effect at speed 5
sudo fury-rgb prism -b 60 -s 5

# Breathing cyan effect
sudo fury-rgb breath -c 0,180,255 -b 70 -s 4

# Explicitly specify SMBus and I2C addresses (faster, skips probing)
sudo fury-rgb static --bus 0 --addrs 0x61,0x63 -c 255,110,15 -b 40

# Check detected DIMM registers
sudo fury-rgb status
```

## Systemd Service (Apply on Boot)
Kingston FURY DDR5 modules reset to default rainbow mode on full power loss. To apply your preferred lighting automatically on boot:

```bash
sudo cp systemd/fury-rgb.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now fury-rgb.service
```

> **Hardware Note:** Sending the apply command (`0x08 = 0x44`) writes settings to the DIMM microcontroller's non-volatile memory. Avoid running `fury-rgb` in tight loops (e.g. per-second telemetry) to prevent unnecessary EEPROM wear.
