// Portable 3.4.1 cubic curve + ADAA2/Fir3; streaming breakpoint adaptation.
#pragma once
#include <algorithm>
#include <cmath>
namespace vdl341 {
// Piecewise-cubic transfer curve on uniform knots, with closed-form 1st/2nd antiderivatives (exact ADAA2).
// Outside [lo, hi] the curve continues linearly with its edge value and slope (tables are generated wide enough
// that the edge slope is the intended asymptotic behaviour).
// Included inside portable namespace vdl341.


struct Curve
{
    const double* c = nullptr;      // n segments x 4 coefficients (local s = u - knot_i): c0 + c1 s + c2 s^2 + c3 s^3
    const double* F1k = nullptr;    // F1 at knot i (i = 0..n)
    const double* F2k = nullptr;    // F2 at knot i
    int n = 0; double lo = -1, h = 1, hi = 1, inv = 1;
    double yLo = 0, yHi = 0, sLo = 0, sHi = 0;   // edge value and slope

    void init (const double* coef, const double* f1, const double* f2, int segments, double lower, double step)
    {
        c = coef; F1k = f1; F2k = f2; n = segments; lo = lower; h = step; hi = lo + h * n; inv = 1.0 / h;
        yLo = c[0]; sLo = c[1];
        const double* q = c + 4 * (n - 1);
        yHi = q[0] + h * (q[1] + h * (q[2] + h * q[3])); sHi = q[1] + h * (2 * q[2] + h * 3 * q[3]);
    }
    int seg (double u) const { int i = (int) ((u - lo) * inv); return i < 0 ? 0 : (i >= n ? n - 1 : i); }
    double knot (int i) const { return lo + h * i; }

    double f (double u) const
    {
        if (u <= lo) return yLo + sLo * (u - lo);
        if (u >= hi) return yHi + sHi * (u - hi);
        const int i = seg (u); const double s = u - knot (i), *q = c + 4 * i;
        return q[0] + s * (q[1] + s * (q[2] + s * q[3]));
    }
    double F1 (double u) const
    {
        if (u <= lo) { const double t = u - lo; return t * (yLo + 0.5 * sLo * t); }
        if (u >= hi) { const double t = u - hi; return F1k[n] + t * (yHi + 0.5 * sHi * t); }
        const int i = seg (u); const double s = u - knot (i), *q = c + 4 * i;
        return F1k[i] + s * (q[0] + s * (q[1] / 2 + s * (q[2] / 3 + s * q[3] / 4)));
    }
    double F2 (double u) const
    {
        if (u <= lo) { const double t = u - lo; return t * t * (0.5 * yLo + sLo * t / 6); }
        if (u >= hi) { const double t = u - hi; return F2k[n] + F1k[n] * t + t * t * (0.5 * yHi + sHi * t / 6); }
        const int i = seg (u); const double s = u - knot (i), *q = c + 4 * i;
        return F2k[i] + F1k[i] * s + s * s * (q[0] / 2 + s * (q[1] / 6 + s * (q[2] / 12 + s * q[3] / 20)));
    }
    // knots strictly inside (a, b) in the parameter t = (knot - from) / (to - from); used by the quadrature fallback
    template <class Cb> void breaks (double from, double to, Cb cb) const
    {
        const double a = std::min (from, to), b = std::max (from, to);
        if (b <= lo || a >= hi || ! (b > a)) return;
        int i0 = (int) std::ceil ((std::max (a, lo) - lo) * inv), i1 = (int) std::floor ((std::min (b, hi) - lo) * inv);
        for (int i = (to > from ? std::max(0, i0) : std::min(n, i1));
             (to > from ? i <= std::min(n, i1) : i >= std::max(0, i0)); i += (to > from ? 1 : -1))
        {
            const double t = (knot (i) - from) / (to - from);
            if (t > 0.0 && t < 1.0) cb (t);
        }
    }
};

    // Four-point Gauss-Legendre on [0,1]: exact through degree 7 within each segment (split at every breakpoint of fn).
    inline constexpr double kGlT[4] = { 0.06943184420297371, 0.33000947820757187, 0.6699905217924281, 0.9305681557970262 };
    inline constexpr double kGlW[4] = { 0.17392742256872693, 0.32607257743127307, 0.32607257743127307, 0.17392742256872693 };

    template <class Fn, class F> double integrateSegments (const Fn& fn, double from, double to, F eval)
    {
        // Curve::breaks yields t in ascending order. Integrate each interval immediately;
        // no fixed knot capacity, allocation, sorting or silently dropped crossings.
        double y = 0, previous = 0;
        auto interval = [&] (double end) {
            const double width = end - previous;
            for (int k = 0; k < 4; ++k) {
                const double t = previous + width * kGlT[k];
                y += width * kGlW[k] * eval(t, from + t * (to-from));
            }
            previous = end;
        };
        fn.breaks(from, to, [&] (double t) { interval(t); });
        interval(1.0);
        return y;
    }

    // 2nd-order ADAA: y = 2 / (x0 - x2) * (D(x0, x1) - D(x1, x2)),  D(a, b) = (F2(a) - F2(b)) / (a - b)
    // (group delay 1 sample). Near-equal arguments use a stable limiting expression; the x0~x2
    // branch uses their midpoint (error O((x0-x2)^2)), with integration split at clamp boundaries:
    //   D(a, b)  = int_0^1 F1(b + t (a - b)) dt,      x0 -> x2:  y = 2 int_0^1 t f(x1 + t (xm - x1)) dt.
    struct Adaa2
    {
        double x1 = 0, x2 = 0, D1 = 0, F2x1 = 0;
        template <class Fn> double dd (const Fn& fn, double a, double b, double F2a, double F2b) const
        {
            if (a == b) return fn.F1 (a);                       // exact limit; silence / DC / held samples
            if (std::abs (a - b) < 1.0e-5 * (1.0 + std::abs (a) + std::abs (b)))
            { return integrateSegments (fn, b, a, [&] (double, double u) { return fn.F1 (u); }); }
            return (F2a - F2b) / (a - b);
        }
        template <class Fn> void prime (const Fn& fn, double a2, double a1)
        {
            x2 = a2; x1 = a1; F2x1 = fn.F2 (a1); D1 = dd (fn, a1, a2, F2x1, fn.F2 (a2));
        }
        template <class Fn> double step (const Fn& fn, double x0)
        {
            const double F2x0 = fn.F2 (x0), D0 = dd (fn, x0, x1, F2x0, F2x1), dx = x0 - x2;
            double y;
            if (x0 == x1 && x1 == x2) y = fn.f (x1);              // exact limit, no quadrature (CPU on silence/DC)
            else if (std::abs (dx) < 1.0e-3 * (1.0 + std::abs (x0) + std::abs (x2)))
            {
                const double xm = 0.5 * (x0 + x2);
                y = 2 * integrateSegments (fn, x1, xm, [&] (double t, double u) { return t * fn.f (u); });
            }
            else y = 2.0 * (D0 - D1) / dx;
            x2 = x1; x1 = x0; D1 = D0; F2x1 = F2x0;
            return y;
        }
    };

    // 3-tap symmetric FIR [c, 1 - 2c, c] (delay 1) flattening the ADAA low-pass (1 + 2cos w)/3:
    // flat within 0.05 dB to 20 kHz at 44.1/48 kHz x4. ADAA (1) + FIR (1) = the 2 samples at 4x that
    // keep the total latency at 76.
    struct Fir3
    {
        float h1 = 0, h2 = 0;
        float step (float x) { const float y = kC * (x + h2) + (1 - 2 * kC) * h1; h2 = h1; h1 = x; return y; }
        static constexpr float kC = -0.38f;
    };


}
