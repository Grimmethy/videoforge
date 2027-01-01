import importlib.util
import inspect
import math
import os
import unittest

_HERE = os.path.dirname(os.path.abspath(__file__))
_PATH = os.path.normpath(os.path.join(_HERE, "..", "src", "landmark-smoothing.py"))
_spec = importlib.util.spec_from_file_location("landmark_smoothing", _PATH)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
OneEuroFilter = _mod.OneEuroFilter


def run(samples, min_cutoff, beta, d_cutoff, max_gap):
    f = OneEuroFilter()
    return [f(x, t, min_cutoff, beta, d_cutoff, max_gap) for x, t in samples]


def reference(xs, ts, min_cutoff, beta, d_cutoff):
    def alpha(c, dt):
        tau = 1.0 / (2 * math.pi * c)
        return 1.0 / (1.0 + tau / dt)
    out = [xs[0]]
    x_prev, t_prev, dx_prev, y_prev = xs[0], ts[0], 0.0, xs[0]
    for x, t in zip(xs[1:], ts[1:]):
        dt = t - t_prev
        dx = (x - x_prev) / dt
        ad = alpha(d_cutoff, dt)
        edx = ad * dx + (1 - ad) * dx_prev
        a = alpha(min_cutoff + beta * abs(edx), dt)
        y = a * x + (1 - a) * y_prev
        out.append(y)
        x_prev, t_prev, dx_prev, y_prev = x, t, edx, y
    return out


XS = [math.sin(i * 0.3) + 0.1 * ((i * 7) % 5) for i in range(50)]


class OneEuroFilterTests(unittest.TestCase):
    def test_25fps_uses_real_dt_and_matches_reference(self):
        ts25 = [i / 25.0 for i in range(50)]
        ts1 = [float(i) for i in range(50)]
        got = run(list(zip(XS, ts25)), 1.0, 0.5, 1.0, 10.0)
        ref = reference(XS, ts25, 1.0, 0.5, 1.0)
        for g, r in zip(got, ref):
            self.assertAlmostEqual(g, r, places=12)
        got_dt1 = run(list(zip(XS, ts1)), 1.0, 0.5, 1.0, 10.0)
        self.assertNotAlmostEqual(got[-1], got_dt1[-1], places=6)

    def test_min_cutoff_comes_from_argument(self):
        samples = list(zip(XS, [i / 25.0 for i in range(50)]))
        a = run(samples, 0.5, 0.0, 1.0, 10.0)
        b = run(samples, 5.0, 0.0, 1.0, 10.0)
        self.assertNotAlmostEqual(a[-1], b[-1], places=6)

    def test_first_sample_returned_unchanged(self):
        self.assertEqual(run([(5.0, 0.0)], 1.0, 0.0, 1.0, 1.0), [5.0])

    def test_nan_leaves_state_unchanged(self):
        clean = [(1.0, 0.0), (2.0, 0.04), (3.0, 0.08), (4.0, 0.12)]
        f_clean = OneEuroFilter()
        out_clean = [f_clean(x, t, 1.0, 0.0, 1.0, 1.0) for x, t in clean]
        f = OneEuroFilter()
        out = [f(1.0, 0.0, 1.0, 0.0, 1.0, 1.0), f(2.0, 0.04, 1.0, 0.0, 1.0, 1.0)]
        nan_out = f(float("nan"), 0.08, 1.0, 0.0, 1.0, 1.0)
        self.assertEqual(nan_out, out[-1])
        out.append(f(3.0, 0.08, 1.0, 0.0, 1.0, 1.0))
        out.append(f(4.0, 0.12, 1.0, 0.0, 1.0, 1.0))
        self.assertAlmostEqual(out[2], out_clean[2], places=12)
        self.assertAlmostEqual(out[3], out_clean[3], places=12)

    def test_nonpositive_dt_returns_last_good_output(self):
        f = OneEuroFilter()
        f(1.0, 0.0, 1.0, 0.0, 1.0, 1.0)
        y1 = f(2.0, 0.04, 1.0, 0.0, 1.0, 1.0)
        self.assertEqual(f(9.0, 0.04, 1.0, 0.0, 1.0, 1.0), y1)
        self.assertEqual(f(9.0, 0.01, 1.0, 0.0, 1.0, 1.0), y1)

    def test_gap_above_max_resets_filter(self):
        f = OneEuroFilter()
        f(1.0, 0.0, 1.0, 0.0, 1.0, 1.0)
        f(2.0, 0.04, 1.0, 0.0, 1.0, 1.0)
        self.assertEqual(f(7.0, 100.0, 1.0, 0.0, 1.0, 1.0), 7.0)
        fresh = OneEuroFilter()
        fresh(7.0, 100.0, 1.0, 0.0, 1.0, 1.0)
        self.assertAlmostEqual(f(8.0, 100.04, 1.0, 0.0, 1.0, 1.0), fresh(8.0, 100.04, 1.0, 0.0, 1.0, 1.0), places=12)

    def test_nonfinite_first_sample_raises(self):
        with self.assertRaises(ValueError):
            OneEuroFilter()(float("nan"), 0.0, 1.0, 0.0, 1.0, 1.0)

    def test_call_has_no_defaults(self):
        params = inspect.signature(OneEuroFilter.__call__).parameters
        for name in ("x", "t", "min_cutoff", "beta", "d_cutoff", "max_gap"):
            self.assertIs(params[name].default, inspect.Parameter.empty, name)


if __name__ == "__main__":
    unittest.main()
