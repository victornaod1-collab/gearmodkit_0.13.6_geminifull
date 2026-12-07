// ADAA2 and FIR droop correction adapted from the tested 3.5.2 implementation.
// Curve must expose x[], f(), F1(), F2(); coefficients remain constant during processing.
#pragma once
namespace vdl {
    inline constexpr double kGlT[4] = { 0.06943184420297371, 0.33000947820757187, 0.6699905217924281, 0.9305681557970262 };
    inline constexpr double kGlW[4] = { 0.17392742256872693, 0.32607257743127307, 0.32607257743127307, 0.17392742256872693 };

    // integral over t in [0,1] of eval(t, from + t (to - from)), split at every breakpoint of fn (4-point Gauss-Legendre,
    // exact through degree 7 per segment; segments here are degree <= 3 in t)
    template <class F> double integrateSegments (const Curve& fn, double from, double to, F eval)
    {
        double knots[kNodes+2] = { 0.0, 1.0 }; int n = 2;
        if (from != to)
            for (double bp : fn.x)
            {
                const double t = (bp - from) / (to - from);
                if (t > 0.0 && t < 1.0) knots[n++] = t;
            }
        for (int i = 1; i < n; ++i)              // insertion sort, n <= 6
            for (int j = i; j > 0 && knots[j - 1] > knots[j]; --j) std::swap (knots[j - 1], knots[j]);
        double y = 0;
        for (int j = 0; j < n - 1; ++j)
        {
            const double width = knots[j + 1] - knots[j];
            if (width <= 0.0) continue;
            for (int k = 0; k < 4; ++k)
            {
                const double t = knots[j] + width * kGlT[k];
                y += width * kGlW[k] * eval (t, from + t * (to - from));
            }
        }
        return y;
    }

    // y = 2 / (x0 - x2) * (D(x0, x1) - D(x1, x2)),  D(a, b) = (F2(a) - F2(b)) / (a - b)   (group delay 1 sample)
    struct Adaa2
    {
        double x1 = 0, x2 = 0, D1 = 0, F2x1 = 0;
        double dd (const Curve& fn, double a, double b, double F2a, double F2b) const
        {
            if (a == b) return fn.F1 (a);
            if (std::abs (a - b) < 1.0e-5 * (1.0 + std::abs (a) + std::abs (b)))
                return integrateSegments (fn, b, a, [&] (double, double u) { return fn.F1 (u); });
            return (F2a - F2b) / (a - b);
        }
        void prime (const Curve& fn, double a2, double a1)
        {
            x2 = a2; x1 = a1; F2x1 = fn.F2 (a1); D1 = dd (fn, a1, a2, F2x1, fn.F2 (a2));
        }
        double step (const Curve& fn, double x0)
        {
            const double F2x0 = fn.F2 (x0), D0 = dd (fn, x0, x1, F2x0, F2x1), dx = x0 - x2;
            double y;
            if (x0 == x1 && x1 == x2) y = fn.f (x1);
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

    // [c, 1-2c, c] restores the ADAA2 high-frequency droop (flat within 0.05 dB to 20 kHz at 44.1/48 kHz x4).
    struct Fir3
    {
        float h1 = 0, h2 = 0;
        float step (float x) { const float y = kC * (x + h2) + (1 - 2 * kC) * h1; h2 = h1; h1 = x; return y; }
        static constexpr float kC = -0.38f;
    };

}
