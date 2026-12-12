# erhai-opd2415-linux

Linux kernel for the OnePlus Pad 3 (OPD2415, `erhai`, SM8750), maintained by
nadelacruz-00.

This tree is based on TheMojoMan's
[oneplus-erhai-linux](https://github.com/TheMojoMan/oneplus-erhai-linux),
branch `erhai/7.3.6` at `f1f55401aa3`. It adds fixes picked from yzddmr6's
[linux-sm8750](https://github.com/yzddmr6/linux-sm8750) (OnePlus Pad 2 Pro,
same board).

## Branches

| Branch | Content |
|---|---|
| `opd2415/7.3.6` | `erhai/7.3.6` plus the picks below. This is the maintained line. |
| `erhai/*` | Copies of TheMojoMan's branches at the time of the fork. |

## Picks from yzddmr6/linux-sm8750

Each commit keeps its original author. They are applied in yzddmr6's order.

| Area | Commits | Effect |
|---|---|---|
| Suspend and wake | `f79ee4a21e`, `c7faa89465` gpio-keys | The lid switch does not end a suspend after CX collapse. A lid opened while suspend starts wakes the tablet. |
| Suspend and wake | `e795ae8632` dwc3-qcom | No SoC reset when a USB cable is removed during s2idle. |
| Suspend and wake | `2713a2eea5`, `3fbbe885f8`, `36bdafd4f7`, `020b2ebb54` qcom-pdc | Wake GPIOs get the correct trigger type in the PDC SPI registers. |
| Suspend and wake | `79eb88c1d4` bq27xxx | Gauge access does not run into system sleep. Inert on this tablet: no device binds to `bq27xxx-battery` (the battery is `erhai-adsp-bat`). |
| Display | `dfd7b23150`, `32bf5e5fd7` dpu | The core clock request is capped at the highest OPP, and the OPP vote is restored before the clocks start on resume. The second needs the first. |
| Memory | own fix, `erhai.dts` | The ADSP FastRPC remote heap is `no-map`, not reusable CMA. FastRPC gives it to the ADSP at probe, so pages that Linux lent out from it caused synchronous external aborts (b8, 2026-12-11). |
| Video | own fix, `d7608bb8c46` iris | Dynamic resolution change works: the empty PSC_LAST capture buffer reaches the client, and empty buffers are not requeued during a source change or drain (that requeue made the firmware fail the session). |
| Bluetooth | own fix, `971cbe0230a`, `2278f8d7313` hci_qca | No "Frame reassembly failed (-84)" at power-on: type-0x34 PERI replies are framed exactly, an unclaimed one (the chip sends the TME-L NAK twice) is logged and dropped, and the byte received during the 8 Mbaud switch is dropped. |
| Bluetooth | own fix, `898f437fc92`, `7a2e6383d88`, `e1bb6840452` hci_qca | Power-on is about 3 s faster (4.3 s to 1.4 s): the wait after PeriReset is 100 ms, because the chip never sends "Peri Patching Completed". Runtime knobs in `/sys/module/hci_uart/parameters/`: `erhai_peri_reset_wait_ms` (100), `erhai_tmel` (Y), `erhai_peri_init` (Y; N breaks Bluetooth). |
| Regulators | `4bad27179a`, `73f05c9877` qcom-rpmh | The boot readback does not change a rail's voltage or mode. |
| Bluetooth | `2537f0506b` hci_qca | IBS state is reset on power off (WCN7880 fails after a quick off/on). |
| Wi-Fi | `390334be50` ath12k | MHI is unprepared when power-up fails (memory leak). |
| Video | `13a063b586`, `63a7e3e24b`, `0617a53fb5`, `35c2438820` iris | VP9 timestamps, 64-buffer capture pools, drain on resolution change, encoder deblocking controls. |

Not picked: `73d704218e` (adreno_remove) needs
`msm_gpu_use_separate_drm_dev()` from the GMU series (`6a269e82fc`), which does
not apply yet. Also not picked: the SMP2P sleepstate notifier (`875b9a8335`, `cd1e308146`,
`dad425107c`). Its follow-up does not apply cleanly and it was observed only
on the Xiaomi Pad 8 Pro.

## Build on the tablet

```sh
NO_PULL=1 DEB_REV=<n> ./build-kernel.sh
```

- Use `NO_PULL=1`. Without it the script fetches `origin`, checks out the
  branch and runs `git reset --hard` on it.
- Set `DEB_REV` to a value that the PPA does not use. A PPA build with the
  same `+b<n>` suffix will otherwise replace this one.
- The release string stays `7.3.6-sm8750-themojoman`, so packages that ship
  modules for that release (for example the camera `v4l2loopback`) still load.

## Tests

`opd2415-tests/` holds the source checks (`test_tree.py`) and the on-device
runner (`erhai-ktest`). Its README gives the before/after workflow.
