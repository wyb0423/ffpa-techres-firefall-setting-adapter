"""Check event frame geometry without the external art archive."""
import unittest
from pathlib import Path

from ffpa_png_to_dds import geometry, load_config


class EventCropTests(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config()
        self.events = [e for e in self.cfg['outputs'] if e['window'] == 'event_window']

    def test_compensation_is_limited_to_ordinary_events(self):
        self.assertEqual(len(self.events), 14)
        self.assertEqual(len({e['source'] for e in self.events}), 10)
        self.assertEqual(len({e['output'] for e in self.events}), 14)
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

    def test_shared_scene_variants(self):
        expected = {
            'compact_assembly_long': {'ffpa_sc.103', 'ffpa_sc.108'},
            'crisis_hegemony_short': {'ffpa_cp.106'},
            'crisis_migration_short': {'ffpa_sc.115'},
            'records_office_medium': {'ffpa_cp.102', 'ffpa_cp.114', 'ffpa_sc.132',
                                      'ffpa_sc.187', 'ffpa_sc.188'},
        }
        outputs = {Path(e['output']).stem: e for e in self.events}
        for variant, keys in expected.items():
            scene, kind = variant.rsplit('_', 1)
            base = outputs[f'ffsc_scene_{scene}_event']
            alternate = outputs[f'ffsc_scene_{variant}_event']
            self.assertEqual(base['source'], alternate['source'])
            self.assertEqual(set(alternate['events'] + alternate.get('protocol_events', [])), keys)
            self.assertFalse(keys.intersection(base['events'] + base.get('protocol_events', [])))
            if kind == 'short':
                self.assertGreater(alternate['frame_ratio'], base['frame_ratio'])
            else:
                self.assertLess(alternate['frame_ratio'], base['frame_ratio'])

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
