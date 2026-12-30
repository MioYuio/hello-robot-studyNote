"""Regression checks for the four maze panels, run with python -m unittest."""
import unittest
from unittest.mock import patch

import numpy as np

import cann_path_integration as maze


class PathIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_data = maze.replay()

    def test_route_includes_last_move_and_never_crosses_a_wall(self):
        route = self.run_data.truth
        np.testing.assert_array_equal(route[0], maze.START)
        np.testing.assert_array_equal(route[-1], maze.START)
        lengths = np.linalg.norm(np.diff(route, axis=0), axis=1)
        self.assertTrue(np.all((lengths > 0) & (lengths <= maze.SPEED * maze.DT + 1e-12)))
        self.assertTrue(all(maze.clear_segment(a, b) for a, b in zip(route, route[1:])))
        self.assertFalse(maze.clear_segment(maze.START, maze.LANDMARKS[1]))
        self.assertFalse(maze.clear_segment((5.5, 7.5), (6.5, 8.5)))  # exact corner contact

    def test_period_crossing_uses_previous_readout(self):
        pair = maze.RingPair((19.95, 0.05))
        np.testing.assert_allclose(pair.advance(np.array([0.1, -0.1])), [20.05, -0.05], atol=1e-5)
        np.testing.assert_allclose(pair.advance(np.array([-0.1, 0.1])), [19.95, 0.05], atol=1e-5)

    def test_same_observations_and_isolated_feedback(self):
        basic = self.run_data
        off = maze.replay(gain=0)
        np.testing.assert_array_equal(basic.open_ring, off.open_ring)
        np.testing.assert_array_equal(basic.odometry, off.odometry)
        np.testing.assert_array_equal(off.cued_ring, off.open_ring)
        np.testing.assert_array_equal(off.calibrated, off.odometry)
        first = min(basic.cues)
        np.testing.assert_array_equal(basic.cued_ring[:first], basic.open_ring[:first])
        self.assertGreater(np.linalg.norm(basic.cued_ring[first] - basic.open_ring[first]), 0.01)
        for i, measurement in basic.cues.items():
            np.testing.assert_array_equal(off.cues[i], measurement)
            self.assertFalse(np.array_equal(measurement, basic.truth[i]))

    def test_snapshot_is_the_position_and_error_shown_at_that_time(self):
        run = self.run_data
        self.assertEqual(len(run.snapshots), 4)
        self.assertTrue(set(run.snapshots).intersection(run.cues))
        self.assertTrue(set(run.snapshots).difference(run.cues))
        errors = run.errors()["cued_ring"]
        for i, sheet in run.snapshots.items():
            self.assertAlmostEqual(run.time[i], i * maze.DT)
            xy = maze.decode_sheet(sheet, run.cued_ring[i - 1])
            np.testing.assert_allclose(xy, run.cued_ring[i], rtol=0, atol=1e-9)
            self.assertAlmostEqual(np.linalg.norm(xy - run.truth[i]), errors[i])

    def test_controller_uses_decoded_position_and_scores_true_arrival(self):
        def biased_readout(pair, step, cue, gain):
            pair.position = pair.position + step + [0, 0.2]
            return pair.position

        with patch.object(maze.RingPair, "advance", biased_readout):
            result = maze.home(limit=2)
        predicted_step = maze.command(result.estimates[1], maze.RETURN[1])
        np.testing.assert_allclose(result.truth[2] - result.truth[1], predicted_step)
        self.assertEqual(result.reason, "timeout")
        self.assertFalse(result.success)
        for radius, arrived in [(0.9, True), (0.35, False)]:
            result = maze.home(radius=radius)
            self.assertEqual(result.reason, "estimated_arrival")
            self.assertEqual(result.success, arrived)
            self.assertEqual(result.error < 0.2, arrived)
            self.assertTrue(all(maze.clear_segment(a, b) for a, b in zip(result.truth, result.truth[1:])))


if __name__ == "__main__":
    unittest.main()
