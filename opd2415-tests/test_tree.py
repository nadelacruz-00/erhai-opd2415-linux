#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Source checks for the opd2415 kernel line. Run from the tree root:

    python3 opd2415-tests/test_tree.py -v

The pogo keyboard, touchpad and board checks are adapted from yzddmr6's
onepluspad-2pro-mainline tests (test_pogo_keyboard_esc.py,
test_pogo_keyboard_touchpad_quirks.py, test_physical_platform.py), moved to
this tree's driver and device tree.
"""
from pathlib import Path
import re
import subprocess
import unittest

TREE = Path(__file__).resolve().parents[1]
BASE = 'f1f55401aa3'  # TheMojoMan erhai/7.3.6 at the fork

# Commit subjects picked from yzddmr6/linux-sm8750 (README-OPD2415.md).
PICKS = [
    'power: supply: bq27xxx: serialize gauge access with system sleep',
    'media: iris: discard unmatched timestamp metadata',
    'media: iris: allow larger capture buffer pools on HFI gen2',
    'FROMLIST: usb: dwc3: qcom: Defer VBUS override update during system suspend',
    'media: iris: finish drains when the final buffer has no valid payload',
    'drm/msm/dpu: cap the core clock request at the highest OPP',
    'drm/msm/dpu: restore the core clock OPP vote before enabling clocks on resume',
    'FROMLIST: Bluetooth: hci_qca: Reset the in-band sleep state on power off',
    'Input: gpio-keys - arm deassertion wakeups only while asserted',
    'irqchip/qcom-pdc: Additionally set type in SPI config registers',
    'irqchip/qcom-pdc: Bound SPI configuration accesses and initialize IRQ routes',
    'irqchip/qcom-pdc: Keep optional SPI registers in the PDC descriptor',
    'irqchip/qcom-pdc: skip SPI type synchronization beyond the mapped window',
    'media: iris: Add deblocking filter controls for HFI gen2',
    'Input: gpio-keys - end a suspend when a wakeup input changes to its wake state',
    'regulator: qcom-rpmh: keep the voltage the bootloader left on a rail',
    'FROMLIST: wifi: ath12k: Unprepare MHI on power up failure',
    "regulator: qcom-rpmh: Don't overwrite the initial mode with the boot readback",
]


def git(*args):
    return subprocess.run(['git', '-C', str(TREE), *args], capture_output=True,
                          text=True, check=True).stdout


class Picks(unittest.TestCase):
    def test_every_pick_is_on_the_branch(self):
        subjects = set(git('log', '--format=%s', f'{BASE}..HEAD').splitlines())
        missing = [s for s in PICKS if s not in subjects]
        self.assertEqual(missing, [])

    def test_picks_keep_their_authors(self):
        authors = set(git('log', '--format=%an', f'{BASE}..HEAD', '--',
                          'drivers', 'arch').splitlines())
        self.assertNotEqual(authors, {'Nico Angelo Dela Cruz'})

    def test_no_root_patches_dir(self):
        # build-kernel.sh applies every patches/*.patch it finds.
        self.assertFalse((TREE / 'patches').exists())


class BuildFiles(unittest.TestCase):
    def test_extra_config_matches_the_running_kernel(self):
        text = (TREE / 'kernel-build-files/extra.config').read_text()
        self.assertIn('CONFIG_GUNYAH_WATCHDOG=y', text)
        self.assertIn('CONFIG_HID_MAGICMOUSE=m', text)

    def test_build_script_defaults(self):
        text = (TREE / 'build-kernel.sh').read_text()
        self.assertIn('nadelacruz-00/erhai-opd2415-linux.git', text)
        self.assertIn('${1:-opd2415/7.3.6}', text)

    def test_release_string_unchanged(self):
        # Packages ship modules for this release (camera v4l2loopback, Magic Mouse).
        text = (TREE / 'arch/arm64/configs/erhai_defconfig').read_text()
        self.assertIn('CONFIG_LOCALVERSION="-sm8750-themojoman"', text)


class Board(unittest.TestCase):
    """Adapted from yzddmr6 tests/test_physical_platform.py."""
    DTS = TREE / 'arch/arm64/boot/dts/qcom/erhai.dts'

    def test_model_and_compatible(self):
        text = self.DTS.read_text()
        self.assertRegex(text, r'model = "OnePlus Pad 3";')
        self.assertRegex(text, r'compatible = "oneplus,erhai", "qcom,sm8750";')

    def test_lid_switch_is_not_wakeup(self):
        # Upstream stopped arming the cover hall switch as a wakeup: a floating
        # line could wake the SoC. The gpio-keys picks still act on this switch.
        text = self.DTS.read_text()
        start = text.index('switch-lid {')
        block = text[start:text.index('};', start) + 2]
        self.assertNotIn('wakeup-event-action', block)
        self.assertNotIn('wakeup-source', block)

    def test_pdc_has_spi_config_region(self):
        # Without the second reg range the qcom-pdc picks do nothing.
        text = (TREE / 'arch/arm64/boot/dts/qcom/sm8750.dtsi').read_text()
        m = re.search(r'compatible = "qcom,sm8750-pdc", "qcom,pdc";\s*reg = ([^;]+);', text)
        self.assertIsNotNone(m)
        self.assertEqual(m.group(1).count('<'), 2)


class PogoKeyboard(unittest.TestCase):
    """Adapted from yzddmr6 tests/test_pogo_keyboard_esc.py and
    tests/test_pogo_keyboard_touchpad_quirks.py."""
    SRC = TREE / 'drivers/input/keyboard/oneplus-pogo-kbd.c'

    @classmethod
    def setUpClass(cls):
        cls.text = cls.SRC.read_text()

    def test_esc_usage_reports_key_esc(self):
        # The cover's Esc key sends consumer usage 0x0224 (AC Back).
        # Mapped to KEY_BACK, GNOME ignores it.
        self.assertRegex(self.text, r'\{\s*0x0?224\s*,\s*KEY_ESC\s*\}')
        self.assertNotRegex(self.text, r'\{\s*0x0?224\s*,\s*KEY_BACK\s*\}')

    def test_touchpad_is_a_clickpad(self):
        self.assertIn('__set_bit(INPUT_PROP_BUTTONPAD, tp->propbit);', self.text)


if __name__ == '__main__':
    unittest.main()
