"""Check event frame geometry without the external art archive."""
import unittest

from ffpa_png_to_dds import geometry, load_config


class EventCropTests(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        self.events = [e for e in self.cfg['outputs'] if e['window'] == 'event_window']

    def test_compensation_is_limited_to_ordinary_events(self):
        self.assertEqual(len(self.events), 10)
        self.assertEqual(self.cfg['windows']['event_window']['size'], [1700, 1200])
        for entry in self.cfg['outputs']:
            with self.subTest(output=entry['output']):
                self.assertFalse(geometry(self.cfg, entry)[0])
                _, _, w, h = entry['crop']
                if entry['window'] == 'event_window':
                    self.assertAlmostEqual(w / h, entry['frame_ratio'], delta=.001)
                    self.assertGreaterEqual(h, 1200)
                else:
                    dw, dh = self.cfg['windows'][entry['window']]['size']
                    self.assertEqual(w * dh, h * dw)
                    self.assertTrue(geometry(self.cfg, dict(entry, frame_ratio=1.6))[0])

    def test_reject_bad_ratio_clipped_subject_or_shifted_centre(self):
        event = self.events[0]
        for change, message in [
            (dict(frame_ratio=None), 'frame_ratio'),
            (dict(crop=[0, 0, 2040, 1440]), 'without upscaling'),
            (dict(crop=[240, 0, 2160, 1350], frame_ratio=1.6), 'safe box'),
            (dict(crop=[0, 0, 2000, 1250], frame_ratio=1.6), 'subject centre'),
        ]:
            with self.subTest(change=change):
                errors, _ = geometry(self.cfg, dict(event, **change))
                self.assertIn(message, ' '.join(errors))


if __name__ == '__main__':
    unittest.main()
