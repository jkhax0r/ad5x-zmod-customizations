"""Purge obstacles must cover the arc motion actually executed by Klipper."""
import importlib.util
import io
import json
import math
from pathlib import Path
import random
import re
import tempfile
import unittest
from unittest.mock import patch

from test_edge_paths import geometry, job, sequential_job, p, distance_point_segment
from test_purge import PurgeHarness

spec = importlib.util.spec_from_file_location('native_arcs',
    Path(__file__).parent/'vendor/klippy/extras/gcode_arcs.py')
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)


class ArcTests(unittest.TestCase):
    def test_low_by_layer_change_protects_vertical_return_point(self):
        data = job('G1 X50 Y100\nG1 Z.25\nG1 X51 E1\nG3 Z.65 I1 J0 P1\nT0\nG1 X60 E1')
        with self.assertRaises(p.PlanError):
            geometry(data, toolchange=True)
        g = geometry(data, toolchange=True, low_toolchange=True)
        self.assertIn(((51., 100.), (51., 100.), .5), g['segments'])
        self.assertIn(((51., 100.), (60., 100.), .5), g['segments'])
        with self.assertRaises(p.PlanError):
            geometry(sequential_job(transition='G1 Z.2\nT0\n'),
                     toolchange=True, low_toolchange=True)

    def test_low_change_contract_rejects_mode_zero_and_changed_maintenance_macros(self):
        h = PurgeHarness()
        source = json.loads((Path(__file__).parent/'fixtures/filament_lift.json').read_text())
        h.objects['configfile'].data['config'].update(source)
        v = h.objects['save_variables'].data['variables']
        v['use_trash_on_print'] = 1
        self.assertTrue(h.objects['ad5x_purge'].low_toolchange_supported())
        v['use_trash_on_print'] = 0
        self.assertFalse(h.objects['ad5x_purge'].low_toolchange_supported())
        v['use_trash_on_print'] = 1
        h.objects['configfile'].data['config']['gcode_macro _GOTO_TRASH']['gcode'] += '\nG1 Z0'
        self.assertFalse(h.objects['ad5x_purge'].low_toolchange_supported())

    def test_points_match_installed_firmware_at_multiple_resolutions(self):
        firmware = native.ArcSupport.__new__(native.ArcSupport)
        firmware.Coord = lambda *v: v
        rng = random.Random(261126)
        for resolution in (.25, 1., 2.5):
            firmware.mm_per_arc_segment = resolution
            for n in range(80):
                start = [rng.uniform(20, 180), rng.uniform(20, 180), rng.uniform(.2, 5)]
                offset = [rng.uniform(-20, 20), rng.uniform(-20, 20)]
                end = [rng.uniform(20, 180), rng.uniform(20, 180), rng.uniform(.2, 5)]
                if n % 4 == 0:  # Full circles, helices, rounded/mismatched radii.
                    end[:2] = start[:2]
                clockwise = bool(n % 2)
                code = 'G2 I%.17g J%.17g P1' % tuple(offset)
                actual = list(p.arc_points(start, end, code, clockwise, resolution, lambda: None))
                expected = firmware.planArc(start, end, offset, clockwise, 0, 1, 2)
                self.assertEqual(len(actual), len(expected))
                for a, b in zip(actual, expected):
                    for x, y in zip(a, b[:3]):
                        self.assertAlmostEqual(x, y, places=10)

    def test_both_arc_bulges_are_protected_not_just_endpoint_chord(self):
        for command, boundary in [('G2', 150.), ('G3', 50.)]:
            g = geometry(job('G1 X50 Y100\nG1 Z.25\n' + command + ' X150 Y100 I50 J0 E1'))
            points = [v for a, b, w in g['segments'] for v in (a, b)]
            extreme = max(v[1] for v in points) if command == 'G2' else min(v[1] for v in points)
            self.assertAlmostEqual(extreme, boundary, delta=.01)
            self.assertTrue(any(distance_point_segment((100, boundary), a, b) <= w
                                for a, b, w in g['segments']))

    def test_full_circle_extrusion_counts_even_when_xy_endpoint_is_unchanged(self):
        g = geometry(job('G1 X50 Y100\nG1 Z.25\nG3 I50 J0 E1'))
        self.assertGreater(len(g['segments']), 300)
        self.assertEqual(g['segments'][0][0], (50., 100.))
        self.assertEqual(g['segments'][-1][1], (50., 100.))

    def test_travel_arc_and_spiral_lift_are_included(self):
        g = geometry(job('G1 X50 Y100\nG1 Z.25\nG1 X51 E1\nG17\nG3 Z2 I1 J0 P1'))
        self.assertGreater(len(g['segments']), 2)
        self.assertTrue(all(w == .5 for a, b, w in g['segments']))
        # The high end of the lift is not a low obstacle, but the rising start is.
        self.assertNotEqual(g['segments'][-1][1], (51., 100.))

    def test_plane_selected_in_header_is_not_lost(self):
        with self.assertRaisesRegex(p.PlanError, 'G17'):
            geometry(job('G1 X50 Y50\nG1 Z.25\nG2 I1 J0 E1', header='G90\nM83\nG18'))

    def test_bad_arc_forms_fail_closed(self):
        for cmd in ['G2 X55 R5', 'G2 X55', 'G2 I0 J0', 'G2 I1 J0 P2',
                    'G2 I1 J0 K1', 'G2 I1 I2 J0', 'G2 Ibad J0',
                    'G91\nG2 I1 J0', 'G19\nG2 I1 J0']:
            with self.subTest(cmd=cmd), self.assertRaises(p.PlanError):
                geometry(job('G1 X50 Y50\nG1 Z.25\nG1 X51 E1\n'+cmd))

    def test_arc_resolution_is_required_bounded_and_cooperative(self):
        for resolution in (None, 0., float('nan'), .000001):
            with self.subTest(resolution=resolution), self.assertRaises(p.PlanError):
                geometry(job('G1 X50 Y100\nG1 Z.25\nG3 I50 J0 E1'), arc_resolution=resolution)
        yields = []
        list(p.arc_points([50,100,.25], [50,100,.25], 'G3 I50 J0', False, .1,
                          lambda: yields.append(1)))
        self.assertGreater(len(yields), 5)

    def test_absolute_extrusion_and_width_carry_through_arc(self):
        g = geometry(job('G1 X50 Y100\nG1 Z.25\n;WIDTH:2\nG2 X150 Y100 I50 J0 E10\n'
                         'G1 X151 E9\nG1 X152 E11', header='G90\nM82'))
        self.assertEqual(g['segments'][-2][2], .5)
        self.assertEqual(g['segments'][-1][2], 1.)
        self.assertTrue(all(w == 1. for a,b,w in g['segments'][:-2]))

    def test_sequential_high_arc_preserves_position_for_later_descent(self):
        data = sequential_job(high='G17\nG3 X98 Y98 I2 J1 E.1\n',
                              transition='G3 X110 Y100 I5 J0\nG1 Z.2\nG1 X160 Y170\n')
        fast = geometry(data)
        with patch.object(p, '_HIGH_RUN', re.compile(rb'(?!)')):
            self.assertEqual(fast, geometry(data))
        self.assertIn(((110.,100.), (160.,170.), .5), fast['segments'])

    def test_runtime_reads_resolution_and_invalidates_cached_plan(self):
        data = job('G1 X80 Y80\nG1 Z.25\nG3 X100 Y80 I10 J0 E1',
                   poly=[(80,80),(100,80),(100,100),(80,100)])
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/'arc.gcode').write_bytes(data)
            h = PurgeHarness()
            h.objects['virtual_sdcard'].sdcard_dirname = tmp
            settings = h.objects['configfile'].data['settings']
            settings['gcode_arcs'] = {'resolution': 1.}
            command = 'PLAN_EDGE_PURGE DRY_RUN=1 FILE="arc.gcode"'
            h.gcode.run_script(command)
            self.assertIn('cached=0', h.messages[-1])
            h.gcode.run_script(command)
            self.assertIn('cached=1', h.messages[-1])
            settings['gcode_arcs']['resolution'] = .5
            h.gcode.run_script(command)
            self.assertIn('cached=0', h.messages[-1])
            self.assertEqual(h.motion, [])


if __name__ == '__main__':
    unittest.main()
