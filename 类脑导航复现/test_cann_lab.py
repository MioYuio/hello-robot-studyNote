"""Numerical checks for the CANN teaching contrasts."""
import unittest

import numpy as np

import cann_lab as cann


class RingTests(unittest.TestCase):
    def test_cut_starts_from_same_state_and_leaks_across_periodic_boundary(self):
        time, intact, cut = cann.memory_trial(angle_deg=179)
        np.testing.assert_array_equal(intact[time <= 12], cut[time <= 12])
        expected = cut[time == 12][0] * (1 - cann.DT) ** round(10 / cann.DT)
        np.testing.assert_allclose(cut[-1], expected)
        self.assertGreater(intact[-1].max(), 0.2 * intact[time == 12].max())
        self.assertAlmostEqual(np.rad2deg(cann.decode(intact[-1])), 179, places=3)

    def test_zero_adaptation_matches_control(self):
        _, _, tracks = cann.tracking_trial(adaptation=0)
        np.testing.assert_allclose(tracks[0, 1:], tracks[1, 1:], atol=1e-10)

    def test_unseen_turn_cannot_change_the_estimate(self):
        time, still, prediction, _baseline, _, _ = cann.grasp_trial(0)
        _, moved, alternate, _baseline, _, _ = cann.grasp_trial(30)
        np.testing.assert_array_equal(prediction[time <= 20], alternate[time <= 20])
        self.assertAlmostEqual(cann.axis_error(still[-1], moved[-1]), 30)
        self.assertLess(cann.axis_error(alternate[-1], moved[-1]), 1)

    def test_axis_symmetry_and_unobservable_point_cloud(self):
        self.assertAlmostEqual(cann.axis_error(np.deg2rad(179), np.deg2rad(1)), 2)
        self.assertIsNone(cann.observed_axis(np.array([[0, 1], [0, -1], [1, 0], [-1, 0]])))


if __name__ == "__main__":
    unittest.main()
