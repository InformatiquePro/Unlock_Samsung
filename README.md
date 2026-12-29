# Unlock_Samsung

[based on this repository](https://github.com/rabaimor/s24u-unlock)

First of all, this method has never been tested on an actual phone; use it at your own risk.  

## How To
You need a samsung with a Qualcomm SoC, in One UI 8,8.5 with a security patch dated August 2026 or earlier (Following this theory, it should work on UI 9 with a September/October security patch; however, upon analysis, traces of a "fix for the fix" are present in the UI 9 firmware.)  
(Only work on B model for now)

First, you need a temp root, with DirtyFrag/GhostLock/...  
You need to download the One UI 7 firmware for YOUR phone, extract BL_XXXX, extract abl.elf.lz4 and you have abl.elf  
Then, backup the toolsfv partition with `dd if=/dev/block/by-name/toolsfv of=/sdcard/toolsfv_backup.img bs=4096` in your phone, after pull in your computer with `adb pull /sdcard/toolsfv_backup.img .`  
In the phone app, call `*#1234#` and note the value for line `AP:`  
You can now clone this repo, copy toolsfv.img, abl.elf in the same folder and run `python3 prepare-unlock.py abl.elf toolsfv.img -b AP` (replace AP with the real value like S936BXXUCDZIF)  

You this is an example of what the program can write :  
```❯ python3 prepare-unlock.py abl.elf toolsfv.img -b S936BXXUCDZIF
Made by InformatiquePro with AI
=== abl.elf ===
  path:   abl.elf
  size:   2470200 bytes
  sha256: 3b3f5bd81d07441906774309549cc6ea42a87856085f3f4c6cdd4f30d826e946
  volume at 0x1000: len 0x259000, file_size 0xbed93
  payload:   781824 bytes (multiple of 512: OK)

=== toolsfv.img ===
  size:   2097152 bytes (3811 non-zero, 0.18%)
  sha256: e81dbe0f70e849d7db53e1a9583b009113b494f495010a12e22c297a895f10cb

=== GENERATING ===
  wrote make-file_adapted.py
  wrote phone_adapted.sh

=== SUMMARY ===
  model:      SM-S936B
  bootloader: S936BXXUCDZIF
  payload:    toolsfv-S936B.bin (781824 bytes)
              sha256 52bff9622f2b2ec7e54f9e3d4d65c17f01a7b5bc55b40dbdf7815e169d280e31

=== NEXT STEPS ===
  1. python3 make-file_adapted.py abl.elf
     -> produces toolsfv-S936B.bin
  2. adb push toolsfv-S936B.bin /data/local/tmp/
  3. adb push phone_adapted.sh /data/local/tmp/phone.sh
  4. adb shell; su
     sh /data/local/tmp/phone.sh look
     # expect 'look: 0 BAD, 0 skipped'
  5. Only then: sh /data/local/tmp/phone.sh write
```
After run follow the ```next steps```
Don't forget before the reboot to run  
```
resetprop ro.boot.other.locked 0
resetprop ro.oem_unlock_supported 1
```
And enable OEM Unlock in settings (the option will appear after the resetprop)  
Now, you can shutdown the phone, press volume +/- and connect a cable to go in the download mode and oem unlock your phone !  
## Important
this scripte was created with AI

