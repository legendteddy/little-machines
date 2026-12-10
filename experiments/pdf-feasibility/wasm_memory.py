# SPDX-License-Identifier: GPL-3.0-or-later
"""Read the declared, non-shared QPDF Wasm32 memory limits without execution."""
import sys
from pathlib import Path

def limits(path):
    binary = Path(path).read_bytes()
    if binary[:8] != b"\0asm\x01\0\0\0":
        raise ValueError("Invalid Wasm version")
    position = 8

    def u32():
        nonlocal position
        n = 0
        for shift in range(0, 35, 7):
            byte = binary[position]
            position += 1
            n |= (byte & 127) << shift
            if byte < 128 and n < 2**32:
                return n
        raise ValueError("Invalid section encoding")

    while position < len(binary):
        section = binary[position]
        position += 1
        length = u32()
        end = position + length
        if end > len(binary):
            raise ValueError("Truncated section")
        if section == 5:
            count, flags = u32(), u32()
            if count != 1 or flags != 1:
                raise ValueError("Expected one non-shared bounded Wasm32 memory")
            pages = (u32(), u32())
            if position != end or pages[0] > pages[1]:
                raise ValueError("Invalid memory range")
            return tuple(p * 65536 for p in pages)
        position = end
    raise ValueError("Expected a defined memory section")

if __name__ == "__main__":
    initial, maximum = limits(sys.argv[1])
    print(f"QPDF linear memory: {initial // 1048576} MiB initial, {maximum // 1048576} MiB maximum")
    if len(sys.argv) == 3 and maximum != int(sys.argv[2]) * 1048576:
        sys.exit("Unexpected maximum")
