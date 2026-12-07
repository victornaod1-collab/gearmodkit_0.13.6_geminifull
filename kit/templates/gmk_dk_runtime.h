// gmk_dk_runtime.h — Gear Mod Kit nodal DK runtime (C++17, header only, no dependencies).
// Same equations as kit/tools/dk.py: descriptor MNA  G x + U Q x' + Ni i(Nv x) = bu u + bdc,
// trapezoidal companion per reactive element (K = 2 fs), Newton on the device ports with SPICE pnjlim.
// Data (matrices, devices, pots) come from `gmk.py dk emit`; never edit numbers by hand.
// Real-time: prepare() allocates; rebuild() (pot change), dc(), gainAt() and process() do not allocate.
#pragma once
#include <cmath>
#include <vector>
#include <algorithm>
#include <complex>

namespace gmkdk {

struct Trip { int r, c; double v; };
struct Pot { int a, b; double tot; int hi; int group; };            // R = tot*x (hi=0) or tot*(1-x) (hi=1), min 1 mOhm
struct Dev {
    int kind;      // 0 diode, 1 BJT, 2 core, 3 JFET, 4 Triode, 5 Op-amp stage 1, 10 Op-amp stage 2, 6 Opto, 7 VCA, 8 OTA, 9 Pentode
    int k;         // first port index
    double p[17];  // diode: IS N RS | BJT: 17 params | core: LS LM L0 | JFET: VTO BETA LAMBDA IS N RD RS | Triode: MU EX KG1 KP KVB ISG NG | Opamp stage 1: A0 VSL VMID VHALF | stage 2: VMID VHALF
    std::vector<int> wpos; std::vector<double> wratio;              // core: winding currents -> DC magnetising current
};
struct Config {
    const char* name; int M, ns, nv;
    std::vector<Trip> G0, U, Q, Nv, Ni;
    std::vector<Trip> bu, bdc, d;                                   // c = 0
    std::vector<Dev> dev; std::vector<Pot> pots; int npotgroups;
    std::vector<double> pot0;                                       // pot group positions of this config (`--set`), 0..1
};

constexpr double VT = 1.38064852e-23 / 1.6021766208e-19 * 300.15;
constexpr double GMIN_DEV = 1e-12;

inline double pnjlim(double vnew, double vold, double vt, double vcrit) {
    if (vnew > vcrit && std::fabs(vnew - vold) > 2 * vt) {
        if (vold > 0) { double arg = 1 + (vnew - vold) / vt; return arg > 0 ? vold + vt * std::log(arg) : vcrit; }
        return std::min(vcrit, vt * std::log(vnew / vt));
    }
    return vnew;
}

// dot product with 4 partial sums (vectorises without -ffast-math)
inline double dot(const double* a, const double* b, int n) {
    double s0 = 0, s1 = 0, s2 = 0, s3 = 0; int i = 0;
    for (; i + 4 <= n; i += 4) { s0 += a[i] * b[i]; s1 += a[i + 1] * b[i + 1]; s2 += a[i + 2] * b[i + 2]; s3 += a[i + 3] * b[i + 3]; }
    for (; i < n; ++i) s0 += a[i] * b[i];
    return (s0 + s1) + (s2 + s3);
}

class Model {
public:
    const Config* c = nullptr;
    int M = 0, ns = 0, nv = 0, nr = 0;
    double fs = 0, K = 0;
    long fails = 0, maxit = 0, samples = 0, iters = 0;
    bool dcok = false;
    bool dcStale = false;                                                  // pots moved since the last dc()

    void prepare(const Config& cfg, double sampleRate, const double* potx) {
        c = &cfg; M = cfg.M; ns = cfg.ns; nv = cfg.nv; nr = 2 + ns + nv;
        dev = cfg.dev;
        blk.assign(nv, 0); bsz.assign(nv, 1);                                 // Ji is block diagonal: 2x2 per BJT, 1x1 otherwise
        for (auto& d : dev) { blk[d.k] = d.k; if (d.kind == 1 || d.kind == 3 || d.kind == 4 || d.kind == 6 || d.kind == 7 || d.kind == 8) { blk[d.k + 1] = d.k; bsz[d.k] = bsz[d.k + 1] = 2; } if (d.kind == 9) { blk[d.k + 1] = d.k; blk[d.k + 2] = d.k; bsz[d.k] = bsz[d.k + 1] = bsz[d.k + 2] = 3; } }
        vcrit.assign(nv, 0);
        for (auto& d : dev) {
            if (d.kind == 0) { double vt = d.p[1] * VT; vcrit[d.k] = vt * std::log(vt / (std::sqrt(2.0) * d.p[0])); }
            if (d.kind == 1) for (int j = 0; j < 2; ++j) { double vt = d.p[3 + j] * VT; vcrit[d.k + j] = vt * std::log(vt / (std::sqrt(2.0) * d.p[0])); }
            if (d.kind == 3) { double vt = d.p[4] * VT; double vc = vt * std::log(vt / (std::sqrt(2.0) * d.p[3])); vcrit[d.k] = vc; vcrit[d.k + 1] = vc; }
            if (d.kind == 4 && d.p[5] > 0.0) { double vt = d.p[6] * VT; vcrit[d.k + 1] = vt * std::log(vt / (std::sqrt(2.0) * d.p[5])); }
            if (d.kind == 6) { double vt = d.p[1] * VT; vcrit[d.k] = vt * std::log(vt / (std::sqrt(2.0) * d.p[0])); }
            if (d.kind == 8) { double vt = d.p[2] * VT; vcrit[d.k + 1] = vt * std::log(vt / (std::sqrt(2.0) * std::max(d.p[1], 1e-30))); }
            if (d.kind == 9 && d.p[6] > 0.0) { double vt = d.p[7] * VT; vcrit[d.k + 2] = vt * std::log(vt / (std::sqrt(2.0) * d.p[6])); }
        }
        Jlu.assign(nv * nv, 0); jpiv.assign(nv, 0); luValid = false;
        G.assign(M * M, 0); Cd.assign(M * M, 0); A.assign(M * M, 0); X.assign(M * nr, 0); piv.assign(M, 0); eqr.assign(M, 1.0); eqc.assign(M, 1.0);
        Um.assign(M * ns, 0); Qm.assign(ns * M, 0); NvM.assign(nv * M, 0); NiM.assign(M * nv, 0); bu.assign(M, 0); bdc.assign(M, 0); dd.assign(M, 0);
        for (auto& t : cfg.U) Um[t.r * ns + t.c] += t.v;
        for (auto& t : cfg.Q) Qm[t.r * M + t.c] += t.v;
        for (auto& t : cfg.Nv) NvM[t.r * M + t.c] += t.v;
        for (auto& t : cfg.Ni) NiM[t.r * nv + t.c] += t.v;
        for (auto& t : cfg.bu) bu[t.r] += t.v;
        for (auto& t : cfg.bdc) bdc[t.r] += t.v;
        for (auto& t : cfg.d) dd[t.r] += t.v;
        for (int i = 0; i < M; ++i) for (int j = 0; j < M; ++j) {                // Cd = U Q
            double acc = 0; for (int q = 0; q < ns; ++q) acc += Um[i * ns + q] * Qm[q * M + j]; Cd[i * M + j] = acc; }
        Pu.assign(nv, 0); Pdc.assign(nv, 0); PU.assign(nv * ns, 0); Km.assign(nv * nv, 0);
        Su.assign(ns, 0); Sdc.assign(ns, 0); SU.assign(ns * ns, 0); SN.assign(ns * nv, 0); DU.assign(ns, 0); DN.assign(nv, 0);
        s.assign(ns, 0); s2.assign(ns, 0); v.assign(nv, 0); vdc.assign(nv, 0); vn.assign(nv, 0); cur.assign(nv, 0); Ji.assign(nv * nv, 0);
        dv.assign(nv, 0); xdc.assign(M, 0); pin.assign(nv, 0); vprev.assign(nv, 0); vsave.assign(nv, 0);
        Wl.assign(nv * nv, 0); Gu.assign(nv, 0); GU.assign(nv * ns, 0); JG.assign(nv * (ns + 1), 0); wpiv.assign(nv, 0);
        Al.assign(ns * ns, 0); Zl.assign(ns * ns, 0); Bl.assign(ns, 0); Cl.assign(ns, 0); zx.assign(ns, 0);
        pot.assign(std::max(cfg.npotgroups, 1), 0.5);                       // potx == nullptr: the positions the config was emitted with
        for (int g = 0; g < cfg.npotgroups; ++g) pot[g] = potx ? potx[g] : (size_t(g) < cfg.pot0.size() ? cfg.pot0[g] : 0.5);
        fs = sampleRate;
        dcok = dc(); dcStale = false;
    }

    // back to the operating point of the current pots: stored copy, or a new dc() after setPots (a bias pot moves it;
    // restoring the old one made a full-scale thump on every reset). No allocation either way.
    void resetToDC() { if (dcStale) { dcok = dc(); dcStale = false; return; } s = sdc; v = vdc; vprev = vdc; dev = devdc; luValid = false; }

    // pot change: matrices only; states stay (the circuit settles to the new bias itself, as the hardware does)
    void setPots(const double* potx) { for (int g = 0; g < c->npotgroups; ++g) pot[g] = potx[g]; rebuild(2 * fs); luValid = false; dcStale = true; }

    // Small-signal gain |H(e^jw)| at f (Hz) of the recursion linearised at the last DC operating point
    // (device Jacobians at vdc of prepare()/resetToDC(), current pots; a bias pot moved since then is seen after resetToDC()). Same discretisation as process(): the level-free reference for
    // gain-reduction metering. O(nv^3 + ns^3), no allocation (safe after setPots on the audio thread).
    double gainAt(double f) {
        eval(vdc.data(), cur.data(), Ji.data());
        const int n = nv;
        for (int q = 0; q < n; ++q) for (int j = 0; j < n; ++j) {           // W = I + Km Ji
            double a = 0; for (int l = blk[j]; l < blk[j] + bsz[j]; ++l) a += Km[q * n + l] * Ji[l * n + j];
            Wl[q * n + j] = a + (q == j ? 1.0 : 0.0);
        }
        for (int k = 0; k < n; ++k) {                                       // LU with partial pivoting
            int pv = k; double best = std::fabs(Wl[k * n + k]);
            for (int i = k + 1; i < n; ++i) if (std::fabs(Wl[i * n + k]) > best) { best = std::fabs(Wl[i * n + k]); pv = i; }
            wpiv[k] = pv; if (pv != k) for (int j = 0; j < n; ++j) std::swap(Wl[k * n + j], Wl[pv * n + j]);
            double d = Wl[k * n + k]; if (d == 0.0) Wl[k * n + k] = d = 1e-30;
            for (int i = k + 1; i < n; ++i) { double fct = (Wl[i * n + k] /= d); if (fct != 0) for (int j = k + 1; j < n; ++j) Wl[i * n + j] -= fct * Wl[k * n + j]; }
        }
        auto wsolve = [&](double* b) {
            for (int k = 0; k < n; ++k) if (wpiv[k] != k) std::swap(b[k], b[wpiv[k]]);
            for (int i = 0; i < n; ++i) { double a = b[i]; for (int j = 0; j < i; ++j) a -= Wl[i * n + j] * b[j]; b[i] = a; }
            for (int i = n - 1; i >= 0; --i) { double a = b[i]; for (int j = i + 1; j < n; ++j) a -= Wl[i * n + j] * b[j]; b[i] = a / Wl[i * n + i]; }
        };
        for (int q = 0; q < n; ++q) Gu[q] = Pu[q];                          // v = W^-1 (Pu u + PU s)
        if (n) wsolve(Gu.data());
        for (int j = 0; j < ns; ++j) { for (int q = 0; q < n; ++q) dv[q] = PU[q * ns + j]; if (n) wsolve(dv.data()); for (int q = 0; q < n; ++q) GU[q * ns + j] = dv[q]; }
        for (int q = 0; q < n; ++q) {                                       // JG = Ji [Gu GU]
            for (int j = 0; j <= ns; ++j) {
                double a = 0;
                for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) a += Ji[q * n + l] * (j == 0 ? Gu[l] : GU[l * ns + j - 1]);
                JG[q * (ns + 1) + j] = a;
            }
        }
        double Dl = Du; for (int q = 0; q < n; ++q) Dl -= DN[q] * JG[q * (ns + 1)];
        for (int a = 0; a < ns; ++a) {
            double b = Su[a]; for (int q = 0; q < n; ++q) b -= SN[a * n + q] * JG[q * (ns + 1)]; Bl[a] = b;
            double c = DU[a]; for (int q = 0; q < n; ++q) c -= DN[q] * JG[q * (ns + 1) + 1 + a]; Cl[a] = c;
            for (int j = 0; j < ns; ++j) { double x = SU[a * ns + j]; for (int q = 0; q < n; ++q) x -= SN[a * n + q] * JG[q * (ns + 1) + 1 + j]; Al[a * ns + j] = x; }
        }
        const std::complex<double> z = std::polar(1.0, 2.0 * 3.14159265358979323846 * f / fs);
        for (int i = 0; i < ns; ++i) { for (int j = 0; j < ns; ++j) Zl[i * ns + j] = -Al[i * ns + j]; Zl[i * ns + i] += z; zx[i] = Bl[i]; }
        for (int k = 0; k < ns; ++k) {                                      // (zI - Al) x = Bl, complex Gauss with pivoting
            int pv = k; double best = std::abs(Zl[k * ns + k]);
            for (int i = k + 1; i < ns; ++i) if (std::abs(Zl[i * ns + k]) > best) { best = std::abs(Zl[i * ns + k]); pv = i; }
            if (pv != k) { for (int j = 0; j < ns; ++j) std::swap(Zl[k * ns + j], Zl[pv * ns + j]); std::swap(zx[k], zx[pv]); }
            std::complex<double> d = Zl[k * ns + k]; if (d == 0.0) Zl[k * ns + k] = d = 1e-30;
            for (int i = k + 1; i < ns; ++i) { const std::complex<double> fct = Zl[i * ns + k] / d; if (fct != 0.0) { for (int j = k + 1; j < ns; ++j) Zl[i * ns + j] -= fct * Zl[k * ns + j]; zx[i] -= fct * zx[k]; } }
        }
        for (int i = ns - 1; i >= 0; --i) { std::complex<double> a = zx[i]; for (int j = i + 1; j < ns; ++j) a -= Zl[i * ns + j] * zx[j]; zx[i] = a / Zl[i * ns + i]; }
        std::complex<double> h = Dl; for (int i = 0; i < ns; ++i) h += Cl[i] * zx[i];
        return std::abs(h);
    }

    double process(double u) {
        for (int q = 0; q < nv; ++q) pin[q] = Pu[q] * u + Pdc[q] + dot(&PU[q * ns], s.data(), ns);
        for (int q = 0; q < nv; ++q) { vn[q] = 2 * v[q] - vprev[q]; vprev[q] = v[q]; }   // linear predictor, junction-limited
        limit(vn.data(), v.data()); std::swap(v, vn);
        if (!newton(pin.data(), 100, 1e-10)) {                              // rare: restart from the last solution, damped
            v = vprev; luValid = false; --fails; --samples;
            if (!newton(pin.data(), 200, 1e-10, true)) {                    // not converged to 1e-10: keep the last finite iterate
                bool fin = true; for (double x : v) fin &= std::isfinite(x);
                if (!fin) v = vprev;                                        // (counted in fails; never output NaN)
            }
        }
        eval(v.data(), cur.data(), nullptr);
        for (auto& d : dev) if (d.kind == 2 && d.p[3] > 0.0) { d.p[4] += (1.0 - std::exp(-1.0 / (fs * 0.002))) * (v[d.k] - d.p[4]); }
        for (auto& d : dev) if (d.kind == 6) { double ic = std::max(cur[d.k], 0.0), uc = d.p[10], tau = (ic > uc) ? d.p[7] : d.p[8]; d.p[10] = uc + (1.0 - std::exp(-1.0 / (fs * std::max(tau, 1e-9)))) * (ic - uc); }
        const double y = Du * u + Ddc + dot(DU.data(), s.data(), ns) - dot(DN.data(), cur.data(), nv);
        for (int i = 0; i < ns; ++i) s2[i] = Su[i] * u + Sdc[i] + dot(&SU[i * ns], s.data(), ns) - dot(&SN[i * nv], cur.data(), nv);
        std::swap(s, s2);
        return y;
    }

private:
    std::vector<double> G, Cd, A, X, Um, Qm, NvM, NiM, bu, bdc, dd, pot, eqr, eqc;
    std::vector<int> piv, blk, bsz;
    std::vector<double> vprev, vsave, vcrit, Jlu, sdc;
    std::vector<int> jpiv;
    bool luValid = false;
    std::vector<Dev> dev, devdc;
    std::vector<double> Pu, Pdc, PU, Km, Su, Sdc, SU, SN, DU, DN, s, s2, v, vdc, vn, cur, Ji, dv, xdc, pin;
    std::vector<double> Wl, Gu, GU, JG, Al, Bl, Cl; std::vector<int> wpiv; std::vector<std::complex<double>> Zl, zx;   // gainAt()
    double Du = 0, Ddc = 0;

    void assembleG() {
        std::fill(G.begin(), G.end(), 0.0);
        for (auto& t : c->G0) G[t.r * M + t.c] += t.v;
        for (auto& p : c->pots) {
            double x = pot[p.group]; double R = std::max(p.tot * (p.hi ? 1 - x : x), 1e-3), g = 1 / R;
            if (p.a >= 0) G[p.a * M + p.a] += g;
            if (p.b >= 0) G[p.b * M + p.b] += g;
            if (p.a >= 0 && p.b >= 0) { G[p.a * M + p.b] -= g; G[p.b * M + p.a] -= g; }
        }
    }

    // Row/col equilibration + LU with partial pivoting of A (M x M) in place, then solve A X = [bu bdc U Ni] (nr columns)
    void factorSolve() {
        for (int i = 0; i < M; ++i) {
            double rmax = 0.0;
            for (int j = 0; j < M; ++j) rmax = std::max(rmax, std::fabs(A[i * M + j]));
            eqr[i] = rmax > 0.0 ? 1.0 / rmax : 1.0;
            for (int j = 0; j < M; ++j) A[i * M + j] *= eqr[i];
        }
        for (int j = 0; j < M; ++j) {
            double cmax = 0.0;
            for (int i = 0; i < M; ++i) cmax = std::max(cmax, std::fabs(A[i * M + j]));
            eqc[j] = cmax > 0.0 ? 1.0 / cmax : 1.0;
            for (int i = 0; i < M; ++i) A[i * M + j] *= eqc[j];
        }
        for (int i = 0; i < M; ++i) piv[i] = i;
        for (int k = 0; k < M; ++k) {
            int p = k; double best = std::fabs(A[k * M + k]);
            for (int i = k + 1; i < M; ++i) if (std::fabs(A[i * M + k]) > best) { best = std::fabs(A[i * M + k]); p = i; }
            if (p != k) { for (int j = 0; j < M; ++j) std::swap(A[k * M + j], A[p * M + j]); std::swap(piv[k], piv[p]); }
            double d = A[k * M + k]; if (d == 0.0) A[k * M + k] = d = 1e-30;
            for (int i = k + 1; i < M; ++i) {
                double f = (A[i * M + k] /= d);
                if (f != 0) for (int j = k + 1; j < M; ++j) A[i * M + j] -= f * A[k * M + j];
            }
        }
        for (int col = 0; col < nr; ++col) {
            for (int i = 0; i < M; ++i) {
                int src = piv[i]; double b;
                if (col == 0) b = bu[src]; else if (col == 1) b = bdc[src];
                else if (col < 2 + ns) b = Um[src * ns + (col - 2)]; else b = NiM[src * nv + (col - 2 - ns)];
                X[i * nr + col] = b * eqr[src];
            }
            for (int i = 0; i < M; ++i) { double acc = X[i * nr + col]; for (int j = 0; j < i; ++j) acc -= A[i * M + j] * X[j * nr + col]; X[i * nr + col] = acc; }
            for (int i = M - 1; i >= 0; --i) { double acc = X[i * nr + col]; for (int j = i + 1; j < M; ++j) acc -= A[i * M + j] * X[j * nr + col]; X[i * nr + col] = acc / A[i * M + i]; }
            for (int i = 0; i < M; ++i) X[i * nr + col] *= eqc[i];
        }
    }

    void rebuild(double Kval) {
        K = Kval; assembleG();
        for (int i = 0; i < M * M; ++i) A[i] = G[i] + K * Cd[i];
        factorSolve();
        auto Xc = [&](int i, int col) { return X[i * nr + col]; };
        for (int q = 0; q < nv; ++q) {
            double a0 = 0, a1 = 0;
            for (int i = 0; i < M; ++i) { double w = NvM[q * M + i]; if (w == 0) continue; a0 += w * Xc(i, 0); a1 += w * Xc(i, 1); }
            Pu[q] = a0; Pdc[q] = a1;
            for (int j = 0; j < ns; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += NvM[q * M + i] * Xc(i, 2 + j); PU[q * ns + j] = acc; }
            for (int j = 0; j < nv; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += NvM[q * M + i] * Xc(i, 2 + ns + j); Km[q * nv + j] = acc; }
        }
        Du = 0; Ddc = 0;
        for (int i = 0; i < M; ++i) { Du += dd[i] * Xc(i, 0); Ddc += dd[i] * Xc(i, 1); }
        for (int j = 0; j < ns; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += dd[i] * Xc(i, 2 + j); DU[j] = acc; }
        for (int j = 0; j < nv; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += dd[i] * Xc(i, 2 + ns + j); DN[j] = acc; }
        for (int a = 0; a < ns; ++a) {                                          // S* = 2K Q X*
            double su = 0, sdc = 0;
            for (int i = 0; i < M; ++i) { double w = 2 * K * Qm[a * M + i]; if (w == 0) continue; su += w * Xc(i, 0); sdc += w * Xc(i, 1); }
            Su[a] = su; Sdc[a] = sdc;
            for (int j = 0; j < ns; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += 2 * K * Qm[a * M + i] * Xc(i, 2 + j); SU[a * ns + j] = acc - (a == j ? 1.0 : 0.0); }
            for (int j = 0; j < nv; ++j) { double acc = 0; for (int i = 0; i < M; ++i) acc += 2 * K * Qm[a * M + i] * Xc(i, 2 + ns + j); SN[a * nv + j] = acc; }
        }
    }

    void eval(const double* vv, double* i, double* Jo) {
        if (Jo) for (int q = 0; q < nv; ++q) for (int l = blk[q]; l < blk[q] + bsz[q]; ++l) Jo[l * nv + q] = 0.0;
        const double g = GMIN_DEV;
        for (auto& d : dev) {
            int k = d.k; const double* p = d.p;
            if (d.kind == 2) {
                double ls = p[0], L = p[1], l0 = p[2], a = (vv[k] + l0) / ls;
                double a0 = std::max(-50.0, std::min(50.0, l0 / ls)), c0 = std::cosh(a0), s0 = std::sinh(a0);
                double ac = std::max(-50.0, std::min(50.0, a)), ch = std::cosh(ac), sh = std::sinh(ac) + (a - ac) * ch;
                double ik = ls / L * (sh - s0) - c0 * vv[k] / L, gk = (ch - c0) / L;
                if (p[3] > 0.0) { double th = std::tanh((vv[k] - p[4]) / ls); ik += p[3] * th; gk += p[3] * (1.0 - th * th) / ls; }
                i[k] = ik; if (Jo) Jo[k * nv + k] = gk;
                continue;
            }
            if (d.kind == 0) {
                double vt = p[1] * VT, e = std::exp(std::min(vv[k] / vt, 200.0));
                double ik = p[0] * (e - 1.0) + g * vv[k], gk = p[0] * e / vt + g;
                if (p[3] > 0.0 && vv[k] < 0.0) {   // breakdown is a reverse-only current (L43: no forward leak, same as dk.py)
                    double ibv = p[4] > 0.0 ? p[4] : 1e-3, vb = (p[5] > 0.0 ? p[5] : p[1]) * VT;   // NBV (absent = N)
                    double er = std::exp(std::min(-(vv[k] + p[3]) / vb, 200.0));
                    double er0 = std::exp(std::max(-p[3] / vb, -200.0));
                    ik -= ibv * (er - er0); gk += ibv * er / vb;
                }
                i[k] = ik; if (Jo) Jo[k * nv + k] = gk;
                continue;
            }
            if (d.kind == 3) {
                const double vgs = vv[k], vgd = vv[k + 1], vto = p[0], beta = p[1], lam = p[2], is = p[3], vt = p[4] * VT;
                double egs = std::exp(std::min(vgs / vt, 200.0)), egd = std::exp(std::min(vgd / vt, 200.0));
                double iggs = is * (egs - 1.0) + g * vgs, ggs = is * egs / vt + g;
                double iggd = is * (egd - 1.0) + g * vgd, ggd = is * egd / vt + g;
                double vds = vgs - vgd, cd = 0.0, dcd_gs = 0.0, dcd_gd = 0.0;
                if (vds >= 0.0) {
                    double vgst = vgs - vto;
                    if (vgst > 0.0) {
                        double lmod = 1.0 + lam * vds;
                        if (vgst <= vds) {
                            cd = beta * vgst * vgst * lmod;
                            dcd_gs = 2.0 * beta * vgst * lmod + beta * vgst * vgst * lam;
                            dcd_gd = -beta * vgst * vgst * lam;
                        } else {
                            cd = beta * vds * (2.0 * vgst - vds) * lmod;
                            dcd_gs = beta * (2.0 * vgst * lmod + vds * (2.0 * vgst - vds) * lam);
                            dcd_gd = -beta * ((2.0 * vgst - 2.0 * vds) * lmod + vds * (2.0 * vgst - vds) * lam);
                        }
                    }
                } else {
                    double vgdt = vgd - vto;
                    if (vgdt > 0.0) {
                        double lmod = 1.0 - lam * vds, va = -vds;
                        if (vgdt <= va) {
                            cd = -beta * vgdt * vgdt * lmod;
                            dcd_gs = beta * vgdt * vgdt * lam;
                            dcd_gd = -2.0 * beta * vgdt * lmod - beta * vgdt * vgdt * lam;
                        } else {
                            cd = -beta * va * (2.0 * vgdt - va) * lmod;
                            dcd_gs = beta * ((2.0 * vgdt - 2.0 * va) * lmod + va * (2.0 * vgdt - va) * lam);
                            dcd_gd = -beta * (2.0 * vgdt * lmod + va * (2.0 * vgdt - va) * lam);
                        }
                    }
                }
                i[k] = cd - iggd; i[k + 1] = iggs + iggd;
                if (Jo) {
                    Jo[k * nv + k] = dcd_gs; Jo[k * nv + k + 1] = dcd_gd - ggd;
                    Jo[(k + 1) * nv + k] = ggs; Jo[(k + 1) * nv + k + 1] = ggd;
                }
                continue;
            }
            if (d.kind == 4) {
                const double vpk = vv[k], vgk = vv[k + 1], mu = p[0], ex = p[1], kg1 = p[2], kp = p[3], kvb = p[4], isg = p[5], ng = p[6];
                if (vpk <= 0.0) {
                    i[k] = g * vpk;
                    if (Jo) { Jo[k * nv + k] = g; Jo[k * nv + k + 1] = 0.0; }
                } else {
                    double sv = std::sqrt(kvb + vpk * vpk);
                    double a = kp * (1.0 / mu + vgk / sv), l1p = 0.0, sig = 0.0;
                    if (a > 50.0) { double ea = std::exp(-a); l1p = a + std::log1p(ea); sig = 1.0 / (1.0 + ea); }
                    else if (a < -50.0) { double ea = std::exp(a); l1p = ea; sig = ea / (1.0 + ea); }
                    else { double ea = std::exp(a); l1p = std::log1p(ea); sig = ea / (1.0 + ea); }
                    double e1 = (vpk / kp) * l1p;
                    if (e1 <= 1e-30) {
                        i[k] = g * vpk;
                        if (Jo) { Jo[k * nv + k] = g; Jo[k * nv + k + 1] = 0.0; }
                    } else {
                        double de1_pk = l1p / kp - (vpk * vpk * vgk / (sv * sv * sv)) * sig;
                        double de1_gk = (vpk / sv) * sig;
                        double coef = (2.0 / kg1) * std::pow(e1, ex);
                        double dcoef = (2.0 * ex / kg1) * std::pow(e1, ex - 1.0);
                        i[k] = coef + g * vpk;
                        if (Jo) { Jo[k * nv + k] = dcoef * de1_pk + g; Jo[k * nv + k + 1] = dcoef * de1_gk; }
                    }
                }
                if (isg > 0.0) {
                    double vt = ng * VT, eg = std::exp(std::min(vgk / vt, 200.0));
                    i[k + 1] = isg * (eg - 1.0) + g * vgk;
                    if (Jo) { Jo[(k + 1) * nv + k] = 0.0; Jo[(k + 1) * nv + k + 1] = isg * eg / vt + g; }
                } else {
                    i[k + 1] = g * vgk;
                    if (Jo) { Jo[(k + 1) * nv + k] = 0.0; Jo[(k + 1) * nv + k + 1] = g; }
                }
                continue;
            }
            if (d.kind == 6) {
                double vt = p[1] * VT, e = std::exp(std::min(vv[k] / vt, 200.0));
                i[k] = p[0] * (e - 1.0) + g * vv[k];
                double xc = std::pow(std::max(p[10], 0.0) / p[3], p[6]), gldr = 1.0 / p[4] + xc / (p[5] + p[9] * xc);
                i[k + 1] = gldr * vv[k + 1];
                if (Jo) { Jo[k * nv + k] = p[0] * e / vt + g; Jo[k * nv + k + 1] = 0.0; Jo[(k + 1) * nv + k] = 0.0; Jo[(k + 1) * nv + k + 1] = gldr; }
                continue;
            }
            if (d.kind == 7) {
                const double ec_mv = p[0], r_in = p[1], i_max = p[2], alpha = std::log(10.0) / (20.0 * ec_mv);
                double av = alpha * vv[k + 1], arg = std::max(-10.0, std::min(10.0, av)), gain = std::exp(arg);
                double iin = vv[k] / r_in, iraw = -iin * gain;
                i[k] = iin; if (Jo) Jo[k * nv + k] = 1.0 / r_in;
                if (i_max > 0.0) {
                    double th = std::tanh(iraw / i_max), sech2 = 1.0 - th * th;
                    i[k + 1] = i_max * th;
                    if (Jo) { Jo[(k + 1) * nv + k] = -(gain / r_in) * sech2; Jo[(k + 1) * nv + k + 1] = (av > -10.0 && av < 10.0) ? (-iin * gain * alpha) * sech2 : 0.0; }
                } else {
                    i[k + 1] = iraw;
                    if (Jo) { Jo[(k + 1) * nv + k] = -gain / r_in; Jo[(k + 1) * nv + k + 1] = (av > -10.0 && av < 10.0) ? (-iin * gain * alpha) : 0.0; }
                }
                continue;
            }
            if (d.kind == 8) {
                const double vt_o = p[0], is_a = p[1], n_a = p[2], vt_a = n_a * VT;
                double ea = std::exp(std::min(vv[k + 1] / vt_a, 200.0)), i_abc = is_a * (ea - 1.0) + g * vv[k + 1], g_abc = is_a * ea / vt_a + g;
                double arg = std::max(-50.0, std::min(50.0, vv[k] / (2.0 * vt_o))), th = std::tanh(arg), sech2 = 1.0 - th * th;
                i[k] = -i_abc * th; i[k + 1] = i_abc;
                if (Jo) { Jo[k * nv + k] = -i_abc * sech2 / (2.0 * vt_o); Jo[k * nv + k + 1] = -g_abc * th; Jo[(k + 1) * nv + k + 1] = g_abc; }
                continue;
            }
            if (d.kind == 9) {
                const double vpk = vv[k], vg2k = vv[k + 1], vg1k = vv[k + 2], mu = p[0], ex = p[1], kg1 = p[2], kg2 = p[3], kp = p[4], kvb = p[5], isg = p[6], ng = p[7];
                if (vpk <= 0.0 || vg2k <= 1e-6) { i[k] = g * vpk; if (Jo) Jo[k * nv + k] = g; }
                else {
                    double a = kp * (1.0 / mu + vg1k / vg2k), ea, l1p, sig;
                    if (a > 50.0) { ea = std::exp(-a); l1p = a + std::log1p(ea); sig = 1.0 / (1.0 + ea); }
                    else if (a < -50.0) { ea = std::exp(a); l1p = ea; sig = ea / (1.0 + ea); }
                    else { ea = std::exp(a); l1p = std::log1p(ea); sig = ea / (1.0 + ea); }
                    double e1 = (vg2k / kp) * l1p;
                    if (e1 <= 1e-30) { i[k] = g * vpk; if (Jo) Jo[k * nv + k] = g; }
                    else {
                        double at = std::atan(vpk / kvb), dat = kvb / (kvb * kvb + vpk * vpk);
                        double base = std::pow(e1, ex) / kg1, dbase = ex * std::pow(e1, ex - 1.0) / kg1;
                        double de1_g2 = l1p / kp - (vg1k / vg2k) * sig, de1_g1 = sig;
                        i[k] = base * at + g * vpk;
                        if (Jo) { Jo[k * nv + k] = base * dat + g; Jo[k * nv + k + 1] = dbase * de1_g2 * at; Jo[k * nv + k + 2] = dbase * de1_g1 * at; }
                    }
                }
                if (vg2k <= 0.0 || (vg2k / mu + vg1k) <= 1e-30) { i[k + 1] = g * vg2k; if (Jo) Jo[(k + 1) * nv + k + 1] = g; }
                else {
                    double u2 = vg2k / mu + vg1k, du2 = ex * std::pow(u2, ex - 1.0) / kg2;
                    i[k + 1] = std::pow(u2, ex) / kg2 + g * vg2k;
                    if (Jo) { Jo[(k + 1) * nv + k + 1] = du2 / mu + g; Jo[(k + 1) * nv + k + 2] = du2; }
                }
                if (isg > 0.0) { double vt = ng * VT, eg = std::exp(std::min(vg1k / vt, 200.0)); i[k + 2] = isg * (eg - 1.0) + g * vg1k; if (Jo) Jo[(k + 2) * nv + k + 2] = isg * eg / vt + g; }
                else { i[k + 2] = g * vg1k; if (Jo) Jo[(k + 2) * nv + k + 2] = g; }
                continue;
            }
            if (d.kind == 5) {                                                   // op-amp stage 1: current-limited gm stage into the pole (slew = VSL / tau)
                const double a0 = p[0], vsl = p[1];
                double th = std::tanh(std::max(-50.0, std::min(50.0, a0 * vv[k] / vsl)));
                i[k] = -vsl * th;
                if (Jo) Jo[k * nv + k] = -a0 * (1.0 - th * th);
                continue;
            }
            if (d.kind == 10) {                                                  // op-amp stage 2: swing limit after the pole
                const double vmid = p[0], vhalf = p[1];
                double th = std::tanh(std::max(-50.0, std::min(50.0, (vv[k] - vmid) / vhalf)));
                i[k] = -(vmid + vhalf * th);
                if (Jo) Jo[k * nv + k] = -(1.0 - th * th);
                continue;
            }
            const double IS = p[0], BF = p[1], BR = p[2], NF = p[3], NR = p[4], VAF = p[5], VAR = p[6], IKF = p[7], IKR = p[8],
                         ISE = p[9], NE = p[10], ISC = p[11], NC = p[12], NKF = p[13];
            double vbe = vv[k], vbc = vv[k + 1];
            double ef = std::exp(std::min(vbe / (NF * VT), 200.0)), er = std::exp(std::min(vbc / (NR * VT), 200.0));
            double cbe = IS * (ef - 1) + g * vbe, gbe = IS * ef / (NF * VT) + g;
            double cbc = IS * (er - 1) + g * vbc, gbc = IS * er / (NR * VT) + g;
            double cben = 0, gben = 0, cbcn = 0, gbcn = 0;
            if (ISE != 0) { double en = std::exp(std::min(vbe / (NE * VT), 200.0)); cben = ISE * (en - 1); gben = ISE * en / (NE * VT); }
            if (ISC != 0) { double en = std::exp(std::min(vbc / (NC * VT), 200.0)); cbcn = ISC * (en - 1); gbcn = ISC * en / (NC * VT); }
            double ova = VAF != 0 ? 1 / VAF : 0, ovb = VAR != 0 ? 1 / VAR : 0;
            double den = 1 - ova * vbc - ovb * vbe; if (std::fabs(den) < 1e-12) den = (den >= 0) ? 1e-12 : -1e-12;
            double q1 = 1 / den, dq1be = q1 * q1 * ovb, dq1bc = q1 * q1 * ova;
            double oik = IKF != 0 ? 1 / IKF : 0, oikr = IKR != 0 ? 1 / IKR : 0;
            double q2 = oik * cbe + oikr * cbc;
            double arg = std::max(1 + 4 * q2, 1e-30), sq = (NKF == 0.5) ? std::sqrt(arg) : std::pow(arg, NKF);
            double qb = q1 * (1 + sq) / 2;
            double dsq = (1 + 4 * q2 > 0) ? ((NKF == 0.5) ? 2.0 / sq : NKF * 4 * std::pow(arg, NKF - 1)) : 0.0;
            double dqbbe = dq1be * (1 + sq) / 2 + q1 * dsq * oik * gbe / 2;
            double dqbbc = dq1bc * (1 + sq) / 2 + q1 * dsq * oikr * gbc / 2;
            double it = (cbe - cbc) / qb;
            i[k] = it - cbc / BR - cbcn;
            i[k + 1] = cbe / BF + cben + cbc / BR + cbcn;
            if (Jo) {
                Jo[k * nv + k] = gbe / qb - it / qb * dqbbe;
                Jo[k * nv + k + 1] = -gbc / qb - it / qb * dqbbc - gbc / BR - gbcn;
                Jo[(k + 1) * nv + k] = gbe / BF + gben;
                Jo[(k + 1) * nv + k + 1] = gbc / BR + gbcn;
            }
        }
    }

    bool limit(double* vnew, const double* vold) {
        bool hit = false;
        for (auto& d : dev) {
            const double* p = d.p; int k = d.k;
            if (d.kind == 2) continue;
            if (d.kind == 0) { double vt = p[1] * VT, a = vnew[k]; double vn = pnjlim(a, vold[k], vt, vcrit[k]); if (p[3] > 0.0 && vn < -p[3]) { double ibv = p[4] > 0.0 ? p[4] : 1e-3, vb = (p[5] > 0.0 ? p[5] : p[1]) * VT; double vcr = vb * std::log(vb / (std::sqrt(2.0) * ibv)); vn = -p[3] - pnjlim(-(vn + p[3]), -(vold[k] + p[3]), vb, vcr); } vnew[k] = vn; hit |= vn != a; continue; }
            if (d.kind == 3) {
                double vt = p[4] * VT, a = vnew[k], b = vnew[k + 1];
                vnew[k] = pnjlim(a, vold[k], vt, vcrit[k]); vnew[k + 1] = pnjlim(b, vold[k + 1], vt, vcrit[k + 1]);
                hit |= (vnew[k] != a) || (vnew[k + 1] != b); continue;
            }
            if (d.kind == 4) {
                if (p[5] > 0.0) { double vt = p[6] * VT, b = vnew[k + 1]; vnew[k + 1] = pnjlim(b, vold[k + 1], vt, vcrit[k + 1]); hit |= vnew[k + 1] != b; }
                continue;
            }
            if (d.kind == 6) { double vt = p[1] * VT, a = vnew[k]; vnew[k] = pnjlim(a, vold[k], vt, vcrit[k]); hit |= vnew[k] != a; continue; }
            if (d.kind == 7) continue;
            if (d.kind == 8) { double vt = p[2] * VT, b = vnew[k + 1]; vnew[k + 1] = pnjlim(b, vold[k + 1], vt, vcrit[k + 1]); hit |= vnew[k + 1] != b; continue; }
            if (d.kind == 9) { if (p[6] > 0.0) { double vt = p[7] * VT, c = vnew[k + 2]; vnew[k + 2] = pnjlim(c, vold[k + 2], vt, vcrit[k + 2]); hit |= vnew[k + 2] != c; } continue; }
            if (d.kind == 5) {
                double vc = p[2] / p[0], vw = 2.0 * p[3] / p[0];
                if ((vold[k] - vc) * (vnew[k] - vc) < 0.0 && std::fabs(vnew[k] - vold[k]) > 5.0 * vw) { vnew[k] = vc; hit = true; }
                continue;
            }
            if (d.kind == 10) continue;
            double a = vnew[k], b = vnew[k + 1];
            vnew[k] = pnjlim(a, vold[k], p[3] * VT, vcrit[k]); vnew[k + 1] = pnjlim(b, vold[k + 1], p[4] * VT, vcrit[k + 1]);
            hit |= (vnew[k] != a) || (vnew[k + 1] != b);
        }
        return hit;
    }

    // Jacobian J = -Km Ji - I at the current v, LU-factored into Jlu (partial pivoting)
    void refreshJ() {
        const double* Kp = Km.data(); const double* Jp = Ji.data(); double* Jm = Jlu.data(); const int n = nv;
        for (int q = 0; q < n; ++q) for (int j = 0; j < n; ++j) {
            double a2 = 0; const int l0 = blk[j], l1 = l0 + bsz[j];
            for (int l = l0; l < l1; ++l) a2 += Kp[q * n + l] * Jp[l * n + j];
            Jm[q * n + j] = -a2 - (q == j ? 1.0 : 0.0);
        }
        for (int k = 0; k < n; ++k) {
            int pv = k; double best = std::fabs(Jm[k * n + k]);
            for (int i = k + 1; i < n; ++i) if (std::fabs(Jm[i * n + k]) > best) { best = std::fabs(Jm[i * n + k]); pv = i; }
            jpiv[k] = pv;
            if (pv != k) for (int j = 0; j < n; ++j) std::swap(Jm[k * n + j], Jm[pv * n + j]);
            double pivv = Jm[k * n + k]; if (pivv == 0.0) Jm[k * n + k] = pivv = 1e-30;
            const double inv = 1.0 / pivv;
            for (int i = k + 1; i < n; ++i) { double f = (Jm[i * n + k] *= inv); if (f != 0) for (int j = k + 1; j < n; ++j) Jm[i * n + j] -= f * Jm[k * n + j]; }
        }
        luValid = true;
    }
    void luSolve(double* b) {
        const int n = nv; const double* Jm = Jlu.data();
        for (int k = 0; k < n; ++k) if (jpiv[k] != k) std::swap(b[k], b[jpiv[k]]);
        for (int i = 0; i < n; ++i) { double acc = b[i]; for (int j = 0; j < i; ++j) acc -= Jm[i * n + j] * b[j]; b[i] = acc; }
        for (int i = n - 1; i >= 0; --i) { double acc = b[i]; for (int j = i + 1; j < n; ++j) acc -= Jm[i * n + j] * b[j]; b[i] = acc / Jm[i * n + i]; }
    }

    double resid(const double* p, const double* vv) {                       // max |p - v - Km i(v)|, +inf if not finite
        eval(vv, cur.data(), nullptr); double m = 0;
        for (int q = 0; q < nv; ++q) { const double a = p[q] - vv[q] - dot(&Km[q * nv], cur.data(), nv); if (!std::isfinite(a)) return INFINITY; m = std::max(m, std::fabs(a)); }
        return m;
    }

    // modified Newton: the LU of J is kept while the iteration contracts (fresh at the first pass of each sample),
    // refreshed when convergence slows, when pnjlim acts, or after a rebuild. Fixed point and stopping test are
    // those of dk.py (|dv| < tol), residual floor 1e-8 V (TS500 cond 2e12 with a Z2V4 breakdown slope: rounding floor between 1e-9 and 1e-8). damped: backtracking on |r| (used only after a failure).
    bool newton(const double* p, int maxiter, double tol, bool damped = false) {
        double prev = 1e300;
        for (int it = 1; it <= maxiter; ++it) {
            const bool needJ = it == 1 || !luValid || damped;
            eval(v.data(), cur.data(), needJ ? Ji.data() : nullptr);
            double rmax = 0; bool finite = true;
            for (int q = 0; q < nv; ++q) {
                const double acc = p[q] - v[q] - dot(&Km[q * nv], cur.data(), nv);
                dv[q] = -acc; finite &= std::isfinite(acc); rmax = std::max(rmax, std::fabs(acc));
            }
            if (!finite) { ++samples; iters += it; ++fails; return false; }
            if (needJ) refreshJ();
            luSolve(dv.data());
            for (int q = 0; q < nv; ++q) vn[q] = v[q] + dv[q];
            bool clamped = limit(vn.data(), v.data());
            if (damped) {                                                   // dk.py NLModel.newton(damped): halve lam on the raw step, junction-limit it again, until |r| shrinks
                double rn = resid(p, vn.data()), lam = 1.0;
                while (lam > 1e-4 && !(rn < rmax)) {
                    lam *= 0.5;
                    for (int q = 0; q < nv; ++q) vn[q] = v[q] + lam * dv[q];
                    limit(vn.data(), v.data());
                    rn = resid(p, vn.data());
                }
                clamped = true;
            }
            double dmax = 0; bool fin2 = true;
            for (int q = 0; q < nv; ++q) { fin2 &= std::isfinite(vn[q]); dmax = std::max(dmax, std::fabs(vn[q] - v[q])); }
            if (!fin2) { ++samples; iters += it; ++fails; return false; }
            std::swap(v, vn);
            if (dmax < tol && rmax < 1e-8) { ++samples; iters += it; maxit = std::max<long>(maxit, it); return true; }
            if (clamped || dmax > 0.25 * prev) luValid = false;
            prev = dmax;
        }
        ++samples; iters += maxiter; maxit = std::max<long>(maxit, maxiter); ++fails; return false;
    }

    // dc() Newton = dk.py NLModel.dc(): plain pass, and when it does not converge (limit cycle, e.g. a REG_ADJ sink + power transistor
    // at the first rail step) restart from the last converged point with the damped pass (L36: TS500 netlist cycled 5 steps, dcok=0).
    bool dcNewton(const double* p) {
        vsave = v;
        if (newton(p, 200, 1e-10)) return true;
        v = vsave; vprev = vsave; luValid = false;
        return newton(p, 200, 1e-10, true);
    }
    bool dc() {                                                                // capacitors open, inductors short; rails ramped
        for (auto& d : dev) { if (d.kind == 2) { d.p[2] = 0.0; d.p[4] = 0.0; } if (d.kind == 6) d.p[10] = 0.0; }
        rebuild(0.0); luValid = false;
        std::fill(v.begin(), v.end(), 0.0);
        bool ok = true; const int steps = 20;
        for (int st = 1; st <= steps; ++st) {
            double a = double(st) / steps;
            for (int q = 0; q < nv; ++q) pin[q] = a * Pdc[q];
            luValid = false;
            ok &= dcNewton(pin.data());
        }
        eval(v.data(), cur.data(), nullptr);
        for (int i = 0; i < M; ++i) { double acc = X[i * nr + 1]; for (int q = 0; q < nv; ++q) acc -= X[i * nr + 2 + ns + q] * cur[q]; xdc[i] = acc; }
        bool settled = false;
        for (int it = 0; it < 100 && !settled; ++it) {                      // re-solve until the cell state matches the LED current
            double dm = 0;
            for (auto& d : dev) if (d.kind == 6) { const double ic = std::max(cur[d.k], 0.0); dm = std::max(dm, std::fabs(ic - d.p[10])); d.p[10] = ic; }
            if (dm < 1e-12) { settled = true; break; }
            luValid = false; ok &= dcNewton(pin.data());
            eval(v.data(), cur.data(), nullptr);
        }
        ok &= settled;
        for (int i = 0; i < M; ++i) { double acc = X[i * nr + 1]; for (int q = 0; q < nv; ++q) acc -= X[i * nr + 2 + ns + q] * cur[q]; xdc[i] = acc; }
        for (auto& d : dev) if (d.kind == 2) {
            double im = 0; for (size_t j = 0; j < d.wpos.size(); ++j) im += d.wratio[j] * xdc[d.wpos[j]];
            d.p[2] = d.p[1] * im;
        }
        vdc = v; vprev = v;
        rebuild(2 * fs); luValid = false; fails = 0; samples = 0; iters = 0; maxit = 0;
        for (int a = 0; a < ns; ++a) { double acc = 0; for (int i = 0; i < M; ++i) acc += Qm[a * M + i] * xdc[i]; s[a] = K * acc; }
        sdc = s; devdc = dev;
        return ok;
    }
};

} // namespace gmkdk
