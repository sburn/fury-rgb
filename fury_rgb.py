#!/usr/bin/env python3
"""Lightweight Linux CLI controller for Kingston FURY Beast/Renegade DDR5 RGB."""

import argparse
import glob
import os
import re
import time

try:
    import smbus
except ImportError:
    try:
        import smbus2 as smbus
    except ImportError as exc:
        raise SystemExit("Error: python3-smbus or smbus2 is required") from exc

__version__ = "0.1.0"

REG_CTRL = 0x08
REG_MODE = 0x09
REG_BRIGHT = 0x20
REG_SPEED = 0x21
REG_DIR = 0x22
REG_COLOR_MODE = 0x30
REG_R = 0x31
REG_G = 0x32
REG_B = 0x33

MODES = {
    "static":   0x00,
    "prism":    0x01,  # Rainbow wave
    "spectrum": 0x02,  # Smooth color cycle
    "slide":    0x03,  # Sliding bar
    "wind":     0x04,  # Wind wave
    "breath":   0x05,  # Breathing
    "comet":    0x06,  # Comet / Lightspeed
    "rain":     0x07,  # Rain
    "firework": 0x08,  # Firework
    "flame":    0x0A,  # Flame
}


def detect_smbus() -> int:
    """Auto-detect primary DRAM SMBus adapter on AMD (PIIX4) or Intel (I801)."""
    adapters = []
    for path in sorted(glob.glob("/sys/bus/i2c/devices/i2c-*")):
        name_file = os.path.join(path, "name")
        if not os.path.exists(name_file):
            continue
        with open(name_file, encoding="utf-8") as f:
            name = f.read().strip()
        match = re.search(r"i2c-(\d+)$", path)
        if not match:
            continue
        bus_num = int(match.group(1))
        if "PIIX4 adapter port 0" in name or "SMBus I801" in name:
            return bus_num
        if "SMBus" in name:
            adapters.append(bus_num)
    if adapters:
        return adapters[0]
    raise RuntimeError("No SMBus adapter found. Load 'i2c-dev' and 'i2c-piix4'/'i2c-i801'.")


def write_reg(bus, addr: int, reg: int, val: int, retries: int = 5) -> None:
    for i in range(1, retries + 1):
        try:
            bus.write_byte_data(addr, reg, val)
            time.sleep(0.025)
            return
        except OSError:
            time.sleep(0.03 * i)
    raise RuntimeError(f"Failed to write 0x{reg:02X}=0x{val:02X} to I2C address 0x{addr:02X}")


def detect_dimms(bus, bus_num: int) -> list[int]:
    """Safely detect Kingston FURY RGB controllers only for populated SPD DIMM slots (0x50-0x57 -> +0x10)."""
    candidate_addrs = []
    for dev_path in sorted(glob.glob(f"/sys/bus/i2c/devices/{bus_num}-005[0-7]")):
        match = re.search(r"-00(5[0-7])$", dev_path)
        if match:
            spd_addr = int(match.group(1), 16)
            candidate_addrs.append(spd_addr + 0x10)

    found = []
    for addr in candidate_addrs:
        try:
            bus.write_byte_data(addr, REG_CTRL, 0x53)
            time.sleep(0.02)
            sig = bus.read_byte_data(addr, REG_MODE)
            bus.write_byte_data(addr, REG_CTRL, 0x44)
            time.sleep(0.02)
            if sig == 0x5A:
                found.append(addr)
        except OSError:
            continue
    return found


def parse_color(color_str: str) -> tuple[int, int, int]:
    parts = [int(x.strip()) for x in color_str.split(",")]
    if len(parts) != 3 or any(not (0 <= x <= 255) for x in parts):
        raise ValueError("Color must be formatted as R,G,B with values 0-255")
    return parts[0], parts[1], parts[2]


def print_status(bus, addrs: list[int]) -> None:
    for addr in addrs:
        write_reg(bus, addr, REG_CTRL, 0x53)
        sig = bus.read_byte_data(addr, REG_MODE)
        br = bus.read_byte_data(addr, REG_BRIGHT)
        r = bus.read_byte_data(addr, REG_R)
        g = bus.read_byte_data(addr, REG_G)
        b = bus.read_byte_data(addr, REG_B)
        write_reg(bus, addr, REG_CTRL, 0x44)
        print(f"DIMM 0x{addr:02X}: sig=0x{sig:02X}, brightness={br}, RGB=({r}, {g}, {b})")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="fury-rgb",
        description="Lightweight Linux CLI controller for Kingston FURY Beast/Renegade DDR5 RGB",
    )
    parser.add_argument("mode", choices=["off", "status", "list"] + list(MODES.keys()), help="Lighting mode or command")
    parser.add_argument("--bus", type=int, default=None, help="SMBus number (auto-detected if omitted)")
    parser.add_argument("--addrs", default=None, help="Comma-separated hex I2C addresses, e.g. 0x61,0x63")
    parser.add_argument("-c", "--color", default="255,255,255", help="RGB color, e.g. 255,110,15")
    parser.add_argument("-b", "--brightness", type=int, default=70, help="Brightness 0-100 (default: 70)")
    parser.add_argument("-s", "--speed", type=int, default=5, help="Animation speed 1-11 (default: 5)")
    parser.add_argument("-d", "--direction", choices=["up", "down"], default="up", help="Animation direction")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args()

    if args.mode == "list":
        print("Available modes: off, " + ", ".join(MODES.keys()))
        return

    bus_num = args.bus if args.bus is not None else detect_smbus()
    bus = smbus.SMBus(bus_num)

    try:
        if args.addrs:
            addrs = [int(x.strip(), 0) for x in args.addrs.split(",") if x.strip()]
        else:
            addrs = detect_dimms(bus, bus_num)
            if not addrs:
                raise SystemExit(
                    f"No Kingston FURY DDR5 RGB modules detected on i2c-{bus_num}. "
                    "Ensure 'spd5118' is loaded or pass --bus and --addrs manually."
                )

        if args.mode == "status":
            print(f"Using SMBus i2c-{bus_num}")
            print_status(bus, addrs)
            return

        r, g, b = parse_color(args.color)
        brightness = max(0, min(100, args.brightness))
        speed = max(1, min(11, args.speed))
        direction = 0x00 if args.direction == "up" else 0x01

        for addr in addrs:
            write_reg(bus, addr, REG_CTRL, 0x53)
            if args.mode == "off":
                write_reg(bus, addr, REG_MODE, MODES["static"])
                write_reg(bus, addr, REG_COLOR_MODE, 0x00)
                write_reg(bus, addr, REG_R, 0)
                write_reg(bus, addr, REG_G, 0)
                write_reg(bus, addr, REG_B, 0)
                write_reg(bus, addr, REG_BRIGHT, 0)
            else:
                mode_code = MODES[args.mode]
                write_reg(bus, addr, REG_MODE, mode_code)
                write_reg(bus, addr, REG_BRIGHT, brightness)
                write_reg(bus, addr, REG_SPEED, speed)
                write_reg(bus, addr, REG_DIR, direction)
                if args.mode in ("static", "breath", "slide", "wind", "comet", "rain"):
                    write_reg(bus, addr, REG_COLOR_MODE, 0x00)
                    write_reg(bus, addr, REG_R, r)
                    write_reg(bus, addr, REG_G, g)
                    write_reg(bus, addr, REG_B, b)
                else:
                    write_reg(bus, addr, REG_COLOR_MODE, 0x01)
            write_reg(bus, addr, REG_CTRL, 0x44)
            time.sleep(0.03)
    finally:
        bus.close()


if __name__ == "__main__":
    main()
