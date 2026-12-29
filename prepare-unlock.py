#!/usr/bin/env python3
"""
prepare-unlock.py - analyze abl.elf + toolsfv.img, generate adapted scripts.

Usage:
    python3 prepare-unlock.py abl.elf toolsfv.img -b S936BXXUCDZIF

If -b is omitted, the bootloader version is prompted. The model is
auto-detected from the bootloader string.

Reads original templates (make-file.py, phone.sh) from the current
directory (or --make-template / --phone-template) and writes:
    make-file_adapted.py   (usable directly)
    phone_adapted.sh       (usable directly)
"""

import argparse
import hashlib
import os
import re
import struct
import sys
import uuid

print("Made by InformatiquePro with AI")

BLOCK = 0x200
FRESH = uuid.UUID('5d1c3a52-7e0b-4c0e-9a41-2f6b8d93c417')
PART_BYTES = 2097152


def words(b):
    return sum(struct.unpack('<%dH' % (len(b) // 2), b)) & 0xffff


def file_sum(head):
    h = bytearray(head)
    h[16] = h[17] = h[23] = 0
    return -sum(h) & 0xff


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def find_fv_starts(abl):
    results = []
    idx = 0
    while True:
        idx = abl.find(b'_FVH', idx)
        if idx == -1:
            break
        fv = idx - 0x28
        if 0 <= fv < len(abl):
            results.append(fv)
        idx += 1
    return results


def try_volume(abl, vol_at):
    if vol_at + 0x40 > len(abl):
        return None
    try:
        length, sig = struct.unpack_from('<QI', abl, vol_at + 0x20)
        hlen, hdr_csum = struct.unpack_from('<HH', abl, vol_at + 0x30)
        blocks, block = struct.unpack_from('<II', abl, vol_at + 0x38)
    except struct.error:
        return None
    if sig != 0x4856465f:
        return None
    if length < 0x40 or vol_at + length > len(abl):
        return None
    if hlen < 0x40 or hlen > length:
        return None
    if block == 0 or blocks * block != length:
        return None
    if words(abl[vol_at:vol_at + hlen]) != 0:
        return None
    vol = abl[vol_at:vol_at + length]
    if hlen + 24 > length:
        return None
    size = int.from_bytes(vol[hlen + 20:hlen + 23], 'little')
    end = hlen + size
    if end > length or size == 0:
        return None
    return dict(vol_at=vol_at, length=length, hlen=hlen, blocks=blocks,
                block=block, file_size=size, end=end, vol=vol)


def make_new_volume(info):
    vol = info['vol']
    hlen = info['hlen']
    end = info['end']
    new = -(-end // BLOCK) * BLOCK
    out = bytearray(vol[:end] + bytes([0xff]) * (new - end))
    struct.pack_into('<Q', out, 0x20, new)
    struct.pack_into('<I', out, 0x38, new // BLOCK)
    out[hlen:hlen + 16] = FRESH.bytes_le
    out[hlen + 16] = file_sum(out[hlen:hlen + 24])
    struct.pack_into('<H', out, 0x32, 0)
    struct.pack_into('<H', out, 0x32, -words(out[:hlen]) & 0xffff)
    return bytes(out), new


def replace_one(content, pattern, replacement, label):
    """Literal string replacement via lambda (no backreference interpretation)."""
    new_content, n = re.subn(pattern, lambda m: replacement, content,
                             count=1, flags=re.MULTILINE)
    if n == 0:
        raise RuntimeError(f"pattern not found for {label}: {pattern}")
    return new_content


def generate_make_file(template_path, output_path, values):
    with open(template_path, 'r') as f:
        content = f.read()
    content = replace_one(content, r"ABL_SHA = '[^']*'",
                          f"ABL_SHA = '{values['abl_sha']}'", 'ABL_SHA')
    content = replace_one(content, r"ABL_SIZE = \d+",
                          f"ABL_SIZE = {values['abl_size']}", 'ABL_SIZE')
    content = replace_one(content, r"VOL_AT = 0x[0-9a-fA-F]+",
                          f"VOL_AT = {values['vol_at']}", 'VOL_AT')
    content = replace_one(content, r"VOL_LEN = 0x[0-9a-fA-F]+",
                          f"VOL_LEN = {values['vol_len']}", 'VOL_LEN')
    content = replace_one(content, r"VOL_SHA = '[^']*'",
                          f"VOL_SHA = '{values['vol_sha']}'", 'VOL_SHA')
    content = replace_one(content, r"OUT_NAME = '[^']*'",
                          f"OUT_NAME = '{values['out_name']}'", 'OUT_NAME')
    content = replace_one(content, r"OUT_SHA = '[^']*'",
                          f"OUT_SHA = '{values['out_sha']}'", 'OUT_SHA')
    content = replace_one(content, r"OUT_SIZE = \d+",
                          f"OUT_SIZE = {values['out_size']}", 'OUT_SIZE')
    with open(output_path, 'w') as f:
        f.write(content)


def generate_phone_sh(template_path, output_path, values):
    with open(template_path, 'r') as f:
        content = f.read()
    dd_bs = 512
    dd_count = values['out_size'] // dd_bs

    content = replace_one(
        content,
        r'NEW_FILE=\$\{NEW_FILE:-[^}]+\}',
        f'NEW_FILE=${{NEW_FILE:-/data/local/tmp/{values["out_name"]}}}',
        'NEW_FILE default')
    content = replace_one(content, r'^MODEL=\S+',
                          f"MODEL={values['model']}", 'MODEL')
    content = replace_one(content, r'^BOOTLOADER=\S+',
                          f"BOOTLOADER={values['bootloader']}", 'BOOTLOADER')
    content = replace_one(content, r'^NEW_SIZE=\d+',
                          f"NEW_SIZE={values['out_size']}", 'NEW_SIZE')
    content = replace_one(content, r'^NEW_SHA=[0-9a-fA-F]+',
                          f"NEW_SHA={values['out_sha']}", 'NEW_SHA')
    content = replace_one(content, r'^STOCK_SIZE=\d+',
                          f"STOCK_SIZE={values['stock_size']}", 'STOCK_SIZE')
    content = replace_one(content, r'^STOCK_SHA=[0-9a-fA-F]+',
                          f"STOCK_SHA={values['stock_sha']}", 'STOCK_SHA')
    content = replace_one(
        content,
        r'dd if="\$NEW_FILE" of="\$TOOLS_FV" bs=\d+ count=\d+',
        f'dd if="$NEW_FILE" of="$TOOLS_FV" bs={dd_bs} count={dd_count}',
        'dd line')
    with open(output_path, 'w') as f:
        f.write(content)
    os.chmod(output_path, 0o755)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('abl', help='abl.elf from One UI 7 firmware')
    parser.add_argument('toolsfv', nargs='?', help='toolsfv.img dump')
    parser.add_argument('-b', '--bootloader',
                        help='Bootloader version (getprop ro.boot.bootloader)')
    parser.add_argument('-m', '--model',
                        help='Model name (auto-detected from bootloader)')
    parser.add_argument('--make-template', default='make-file.py')
    parser.add_argument('--phone-template', default='phone.sh')
    parser.add_argument('--make-out', default='make-file_adapted.py')
    parser.add_argument('--phone-out', default='phone_adapted.sh')
    args = parser.parse_args()

    for path in (args.make_template, args.phone_template):
        if not os.path.isfile(path):
            sys.exit(f"ERROR: template not found: {path}")
    if not os.path.isfile(args.abl):
        sys.exit(f"ERROR: not found: {args.abl}")

    with open(args.abl, 'rb') as f:
        abl = f.read()

    print(f"=== abl.elf ===")
    print(f"  path:   {args.abl}")
    print(f"  size:   {len(abl)} bytes")
    print(f"  sha256: {sha256(abl)}")

    candidates = [0x1000, 0x2000, 0x800, 0x400] + find_fv_starts(abl)
    valid = []
    for c in candidates:
        v = try_volume(abl, c)
        if v:
            valid.append(v)
    if not valid:
        sys.exit("ERROR: no valid Samsung FV volume found in abl.elf")
    info = valid[0]
    print(f"  volume at 0x{info['vol_at']:x}: len 0x{info['length']:x}, "
          f"file_size 0x{info['file_size']:x}")
    print(f"  payload:   {(-(-info['end'] // BLOCK)) * BLOCK} bytes "
          f"(multiple of 512: OK)")

    new_vol, new_size = make_new_volume(info)
    new_sha = sha256(new_vol)

    if args.toolsfv:
        if not os.path.isfile(args.toolsfv):
            sys.exit(f"ERROR: not found: {args.toolsfv}")
        with open(args.toolsfv, 'rb') as f:
            tv = f.read()
        stock_size = len(tv)
        stock_sha = sha256(tv)
        nz = sum(1 for b in tv if b != 0)
        print(f"\n=== toolsfv.img ===")
        print(f"  size:   {len(tv)} bytes ({nz} non-zero, {100*nz/len(tv):.2f}%)")
        print(f"  sha256: {stock_sha}")
        if stock_size != PART_BYTES:
            print(f"  WARNING: size {stock_size} != {PART_BYTES}")
    else:
        print(f"\n=== toolsfv.img ===")
        print("  (not provided - STOCK_SHA will be a placeholder)")
        print("  On phone as root: sha256sum /dev/block/by-name/toolsfv")
        stock_size = PART_BYTES
        stock_sha = "FIX_THIS_SHA_MANUALLY"

    bootloader = args.bootloader
    if not bootloader:
        print("\n=== BOOTLOADER VERSION ===")
        print("On phone as root:")
        print("  getprop ro.boot.bootloader")
        print("  getprop ro.build.version.incremental")
        bootloader = input("Enter bootloader version: ").strip()
        if not bootloader:
            sys.exit("ERROR: bootloader required")

    model = args.model
    if not model:
        m = re.match(r'^([A-Z]\d{3}[A-Z])', bootloader)
        model = 'SM-' + m.group(1) if m else 'SM-UNKNOWN'
    model_code = model.replace('SM-', '')
    out_name = f'toolsfv-{model_code}.bin'

    values = dict(
        abl_sha=sha256(abl), abl_size=len(abl),
        vol_at=f"0x{info['vol_at']:x}", vol_len=f"0x{info['length']:x}",
        vol_sha=sha256(info['vol']),
        out_name=out_name, out_sha=new_sha, out_size=new_size,
        model=model, bootloader=bootloader,
        stock_size=stock_size, stock_sha=stock_sha,
    )

    print(f"\n=== GENERATING ===")
    generate_make_file(args.make_template, args.make_out, values)
    print(f"  wrote {args.make_out}")
    generate_phone_sh(args.phone_template, args.phone_out, values)
    print(f"  wrote {args.phone_out}")

    print(f"\n=== SUMMARY ===")
    print(f"  model:      {model}")
    print(f"  bootloader: {bootloader}")
    print(f"  payload:    {out_name} ({new_size} bytes)")
    print(f"              sha256 {new_sha}")
    if not args.toolsfv:
        print(f"  *** STOCK_SHA is a placeholder - fix before running look ***")

    print(f"\n=== NEXT STEPS ===")
    print(f"  1. python3 {args.make_out} {args.abl}")
    print(f"     -> produces {out_name}")
    print(f"  2. adb push {out_name} /data/local/tmp/")
    print(f"  3. adb push {args.phone_out} /data/local/tmp/phone.sh")
    print(f"  4. adb shell; su")
    print(f"     sh /data/local/tmp/phone.sh look")
    print(f"     # expect 'look: 0 BAD, 0 skipped'")
    print(f"  5. Only then: sh /data/local/tmp/phone.sh write")


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nAborted.")
    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(1)
