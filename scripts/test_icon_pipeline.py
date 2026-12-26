"""Regression checks for the Compact and Accord icon slots."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from check_compact_v2_interface import check_principle_art
from compact_script import child, definitions
from ffpa_png_to_dds import ROOT, icon_alpha, icon_header, load_config, mip_dims, verify_icon


class IconTests(unittest.TestCase):
    def mask(self, inside, size=150):
        return bytes(255 if inside(x, y) else 0 for y in range(size) for x in range(size))

    def test_silhouette_not_ink_quota(self):
        thin = self.mask(lambda x, y: 18 <= x < 132 and 63 <= y < 87)
        broad = self.mask(lambda x, y: (x - 75)**2 + (y - 75)**2 < 60**2)
        for image in (thin, broad):
            icon_alpha(image, 150, slot='badge')

    def test_illegible_or_clipped(self):
        good = self.mask(lambda x, y: (x - 75)**2 + (y - 75)**2 < 48**2)
        for image in (bytes(150**2), bytes([255]) * 150**2, bytes([12]) + good[1:],
                      self.mask(lambda x, y: 50 < x < 100 and 50 < y < 100),
                      self.mask(lambda x, y: 10 < x < 140 and 10 < y < 140),
                      good.replace(b'\xff', b'\xad')):
            with self.assertRaises(ValueError):
                icon_alpha(image, 150, slot='badge')

    def test_hq_keeps_rounded_frame_and_filled_center(self):
        tile = self.mask(lambda x, y: (x - 75)**2 + (y - 75)**2 < 91**2)
        icon_alpha(tile, 150, slot='hq')
        for offset in (0, 75 * 150 + 75):
            broken = bytearray(tile)
            broken[offset] = 255 - broken[offset]
            with self.assertRaises(ValueError):
                icon_alpha(broken, 150, slot='hq')

    def test_reject_incomplete_mips(self):
        size = sum(w * h * 4 for w, h in mip_dims(150, 150))
        with self.assertRaisesRegex(ValueError, 'mip chain'):
            verify_icon(icon_header(150) + bytes(size - 4), slot='badge')

    def test_principle_files(self):
        cfg = load_config()
        check_principle_art([ROOT], cfg)
        for name, receipt in cfg['principle_icons'].items():
            path = Path('gfx/interface/icons/principles_icons') / (name + '.dds')
            data = (ROOT / path).read_bytes()
            self.assertEqual(sha256(data).hexdigest(), receipt['dds_sha256'])
            self.assertEqual(data[:128], icon_header(210))
            verify_icon(data, slot='principle')
            with self.assertRaisesRegex(ValueError, 'mip chain'):
                verify_icon(data[:-4], slot='principle')
            with TemporaryDirectory() as tmp:
                copy = Path(tmp) / path
                copy.parent.mkdir(parents=True)
                copy.write_bytes(data)
                with self.assertRaises(AssertionError):
                    check_principle_art([ROOT, Path(tmp)], cfg)

    def test_principle_silhouette(self):
        mask = self.mask(lambda x, y: 20 < x < 190 and 35 < y < 175, size=210)
        icon_alpha(mask, 210, slot='principle')
        for bad in (b'\xff' + mask[1:], bytes(len(mask)), mask.replace(b'\xff', b'\x90')):
            with self.assertRaises(ValueError):
                icon_alpha(bad, 210, slot='principle')

    def test_principle_bindings_reject_borrowed_icons_at_every_level(self):
        cfg = load_config()
        for name, old in (('reclamation', 'fleet_unification'), ('convergence', 'advanced_research')):
            for level in (1, 2, 3):
                key = f'principle_ffpa_cp_{name}_{level}'
                icon = child(definitions('power_bloc_principles')[key], 'icon')
                with patch.object(icon, 'value', f'"gfx/interface/icons/principles_icons/{old}.dds"'):
                    with self.assertRaisesRegex(AssertionError, key):
                        check_principle_art([ROOT], cfg)


if __name__ == '__main__':
    unittest.main()
