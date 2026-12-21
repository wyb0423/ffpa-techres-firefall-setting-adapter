"""Regression checks for the two physically different slots in the Compact."""
import unittest

from ffpa_png_to_dds import icon_alpha, icon_header, mip_dims, verify_icon


class IconTests(unittest.TestCase):
    def mask(self, inside, size=150):
        return bytes(255 if inside(x, y) else 0 for y in range(size) for x in range(size))

    def test_silhouette_not_ink_quota(self):
        thin = self.mask(lambda x, y: 18 <= x < 132 and 63 <= y < 87)
        broad = self.mask(lambda x, y: (x - 75)**2 + (y - 75)**2 < 60**2)
        for image in (thin, broad):
            icon_alpha(image, 150, building=False)

    def test_illegible_or_clipped(self):
        good = self.mask(lambda x, y: (x - 75)**2 + (y - 75)**2 < 48**2)
        for image in (bytes(150**2), bytes([255]) * 150**2, bytes([12]) + good[1:],
                      self.mask(lambda x, y: 50 < x < 100 and 50 < y < 100),
                      self.mask(lambda x, y: 10 < x < 140 and 10 < y < 140),
                      good.replace(b'\xff', b'\xad')):
            with self.assertRaises(ValueError):
                icon_alpha(image, 150, building=False)

    def test_hq_keeps_rounded_frame_and_filled_center(self):
        tile = self.mask(lambda x, y: (x - 75)**2 + (y - 75)**2 < 91**2)
        icon_alpha(tile, 150, building=True)
        for offset in (0, 75 * 150 + 75):
            broken = bytearray(tile)
            broken[offset] = 255 - broken[offset]
            with self.assertRaises(ValueError):
                icon_alpha(broken, 150, building=True)

    def test_reject_incomplete_mips(self):
        size = sum(w * h * 4 for w, h in mip_dims(150, 150))
        with self.assertRaisesRegex(ValueError, 'mip chain'):
            verify_icon(icon_header(150) + bytes(size - 4), building=False)


if __name__ == '__main__':
    unittest.main()
