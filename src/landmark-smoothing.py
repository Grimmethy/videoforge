# Attribution: the One Euro Filter algorithm is from Casiez, Roussel and Vogel,
# "1 Euro Filter: A Simple Speed-based Low-pass Filter for Noisy Input in Interactive Systems" (CHI 2012).
# The task named kijai's ComfyUI-WanVideoWrapper fantasyportrait/pd_fgc/face_utils.py as a source.
# That file is not present in this checkout, so it was NOT read, copied or license-checked here.
# This code is written from the published algorithm, not from the kijai source.

import math


class OneEuroFilter:
    """Single-channel One Euro Filter. Every argument is supplied by the caller on each call."""

    def __init__(self):
        self._x_prev = None
        self._t_prev = None
        self._dx_prev = 0.0
        self._y_prev = None

    @staticmethod
    def _alpha(cutoff, dt):
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def _reset(self, x, t):
        self._x_prev = x
        self._t_prev = t
        self._dx_prev = 0.0
        self._y_prev = x
        return x

    def __call__(self, x, t, min_cutoff, beta, d_cutoff, max_gap):
        # Non-finite input: return the last good output and keep state. Before any good output, fail loudly.
        if not (math.isfinite(x) and math.isfinite(t)):
            if self._y_prev is None:
                raise ValueError("non-finite input before any good output")
            return self._y_prev
        # First sample: store state and return the input unchanged.
        if self._x_prev is None:
            return self._reset(x, t)
        dt = t - self._t_prev
        # Non-positive time step: return the last good output and keep state.
        if dt <= 0:
            return self._y_prev
        # Gap above the caller's maximum: reset and treat this sample as a first sample.
        if dt > max_gap:
            return self._reset(x, t)
        dx = (x - self._x_prev) / dt
        a_d = self._alpha(d_cutoff, dt)
        edx = a_d * dx + (1.0 - a_d) * self._dx_prev
        cutoff = min_cutoff + beta * abs(edx)
        a = self._alpha(cutoff, dt)
        y = a * x + (1.0 - a) * self._y_prev
        self._x_prev = x
        self._t_prev = t
        self._dx_prev = edx
        self._y_prev = y
        return y
