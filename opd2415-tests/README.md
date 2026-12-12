# opd2415-tests

Tests for the `opd2415/*` kernel line on the OnePlus Pad 3 (OPD2415).

| File | Runs on | What it checks |
|---|---|---|
| `test_tree.py` | the source tree | The picks are on the branch with their own authors, the build files, the board DT (model, lid switch, PDC region) and the pogo keyboard driver. |
| `erhai-ktest` | the booted tablet | Runtime checks for each pick, before and after. The results go to `~/erhai-ktest/`. |

Run `test_tree.py` from the tree root before each build:

```sh
python3 opd2415-tests/test_tree.py -v
```

## Rules for `erhai-ktest`

- Run it as the desktop user in a terminal of the GNOME session. Run `sudo -v` first. The script uses `sudo -n` for each privileged read.
- Every external command has a timeout. A hang is a FAIL.
- Before a step that can reset the tablet, the script writes `~/erhai-ktest/pending.json` with the `boot_id`, and syncs it to disk. If the tablet resets, the next run of any command (or `erhai-ktest status`) records a FAIL for that step.
- `smoke`, `suspend` and `manual` first check the kernel taint. If the kernel oopsed earlier in the boot (taint bit D), the result is INCONCLUSIVE and `suspend`/`manual` stop. Reboot before you test again. A task stuck after an oops can make every suspend fail at `freeze` with `-EAGAIN`.
- Results are PASS, FAIL, SKIP (the pick has nothing to act on) or INCONCLUSIVE (the test could not decide).
- b8 and b100 have the same release string, so they share `/lib/modules/7.3.6-sm8750-themojoman`. Run all baseline tests on b8 **before** you install b100. After the install, a b8 boot loads the b100 modules.

## Workflow

1. **On the old kernel (b8), before the install.** `smoke` and `video` are already recorded (2026-12-12). Run the disruptive tests yourself:

   ```sh
   T=~/Development/erhai-opd2415-linux/opd2415-tests/erhai-ktest
   $T display --cycles 10
   $T suspend --mode s2idle --cycles 5 --seconds 60
   $T bt-cycle --yes --cycles 10
   $T manual lid
   $T manual lid-entry
   $T manual unplug
   $T manual power-key
   ```

2. Back up the b8 modules, install the b100 package and reboot.
   - Slot A (UniXNU `linux` entry): the dpkg hook `erhai-uefi publish` writes the new
     kernel set to the inactive `/boot/erhai.{a,b}` and points `/boot/erhai` at it. The old
     set stays as the rollback (`/usr/lib/erhai-migrate/erhai-uefi rollback`).
   - rEFInd: select the new `.efi` entry.
   - b8 and b100 share `/lib/modules/7.3.6-sm8750-themojoman`, so a rollback to b8 loads
     b100 modules. Keep a copy of the b8 modules to restore with the rollback:
     `sudo cp -a /lib/modules/7.3.6-sm8750-themojoman /var/backups/modules-7.3.6-b8`
3. **On b100**, run the same commands, starting with `smoke` and `video`.
4. Compare each pair of runs:

   ```sh
   $T compare ~/erhai-ktest/<b8-run> ~/erhai-ktest/<b100-run>
   ```

   `FIXED` means the status went up (for example FAIL to PASS). `REGRESSED` means it went down. For `smoke` runs, `compare` also writes a diff of `regulator_summary` (the rpmh picks).

## What each test shows

| Command | Check | Pick | Expected on b100 |
|---|---|---|---|
| `video` | `pick.iris-enc-loop-filter` | `35c2438820` | FAIL on b8, PASS on b100. If not, suspect the harness. |
| `video` | `pick.iris-capture-pool` | `63a7e3e24b` | `max_num_buffers` goes from 32 to 64. |
| `video` | `pick.iris-h264-res-change` | `0617a53fb5` | b8 stops at 30/60 frames at the resolution change. b100 should decode 60/60. |
| `video` | `regress.iris-vp9-res-change` | `13a063b586` | Regression check only. The timestamp bug has no direct trigger. |
| `video` | `regress.iris-hw-roundtrip` | none | b8 cannot decode its own Baseline encoder output. Information only. |
| `display` | `display.cycleN` | `dfd7b23150`, `32bf5e5fd7` | No new `vblank timeout` or `[dpu error]` after a blank and unblank. b8 logged 8 of each in this boot. |
| `suspend` | `suspend.s2idle.cycleN` | `f79ee4a21e`, PDC series | Woken by the RTC, not by `gpio-keys`, with the lid open. `cxsd` must move. If it does not, the result is INCONCLUSIVE. |
| `bt-cycle` | `bt.cycleN` | `2537f0506b` | The controller works after power off and on within 1 s. This disconnects the pens and the Magic Mouse. |
| `manual lid` | `manual.lid-wake` | `f79ee4a21e` | Opening the cover wakes the tablet. |
| `manual lid-entry` | `manual.lid-entry` | `c7faa89465` | Opening the cover during suspend entry aborts the suspend or wakes it at once, not after the 60 s alarm. |
| `manual unplug` | `manual.usb-unplug-s2idle` | `e795ae8632` | No reset when the cable is removed in s2idle. |
| `manual power-key` | `manual.power-key` | PDC series | The power key wakes the tablet. |
| `smoke` | `pick.bq27xxx-sleep` | `79eb88c1d4` | SKIP: no device binds to `bq27xxx-battery` on this tablet. |

`ath12k` (`390334be50`) and the rpmh picks have no safe trigger. Use the `dmesg.health` counters and the `regulator_summary` diff.

## Notes on suspend

- This tablet defaults to `deep`. The gpio-keys picks target `s2idle`, so `suspend` and `manual` set `s2idle` and restore the old value at the end. Use `--mode deep` to test deep.
- The local hook `/usr/local/sbin/erhai-suspend-gnome.sh` writes `MEM_STATE` (default `deep`) to `mem_sleep` itself. `suspend` and `manual` set `MEM_STATE` with `systemctl set-environment` and remove it at the end. Each cycle records the mode that the kernel entered (`PM: suspend entry (...)`) and gives INCONCLUSIVE on a mismatch.
- On b8, `cxsd` and `aosd` stay at 0 for the whole boot: CX never collapses (`cx_vote_at_suspend` shows votes held). The cycle result uses the wake source. `suspend.<mode>.cx-collapse` reports CX on its own. `apss` shows that the CPU cluster slept.
- The script arms the RTC with `rtcwake -m no` and suspends with `systemctl suspend`, so the systemd sleep hooks run. `rtcwake -m mem` skips them.
- With USB power connected, AOSS does not sleep (`aosd +0`). This is expected.
- The method (wake IRQ, per-source `wakeup_count`, `qcom_stats` deltas) follows yzddmr6's `docs/SUSPEND.en.md`.

## Credits

`test_tree.py` adapts three tests from yzddmr6's
[onepluspad-2pro-mainline](https://github.com/yzddmr6/onepluspad-2pro-mainline) (GPL-2.0-only):
`test_pogo_keyboard_esc.py`, `test_pogo_keyboard_touchpad_quirks.py` and `test_physical_platform.py`.
The other 25 tests in that repo check its own packaging, installer and switcher, so they do not apply here.
