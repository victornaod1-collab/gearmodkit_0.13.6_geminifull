// TS500 circuit math. prepare()/build() run off the audio thread; run()/step() are fixed-storage and RT-safe.
#pragma once
#include <algorithm>
#include <cmath>
#include "ModelData.h"
#include "CubicAdaa.h"
namespace vdl { namespace ts500 {
inline constexpr double kPi=3.141592653589793;

// Biquad / first-order section in double (corners down to 1 Hz at 4x rates up to 768 kHz).
struct Bq {
    double b0=1,b1=0,b2=0,a1=0,a2=0,z1=0,z2=0;
    double run(double x) noexcept {const double y=b0*x+z1;z1=b1*x-a1*y+z2;z2=b2*x-a2*y;return y;}
    static double warp(double fs,double wp) noexcept {return wp>0&&wp<3.0*fs?wp/std::tan(wp/(2.0*fs)):2.0*fs;}
    // analog (B0+B1 s+B2 s^2)/(A0+A1 s+A2 s^2), bilinear, prewarped at wp rad/s (wp<=0: none)
    void set2(double B0,double B1,double B2,double A0,double A1,double A2,double fs,double wp) noexcept {
        const double K=warp(fs,wp),K2=K*K,d0=A0+A1*K+A2*K2;
        b0=(B0+B1*K+B2*K2)/d0;b1=2.0*(B0-B2*K2)/d0;b2=(B0-B1*K+B2*K2)/d0;
        a1=2.0*(A0-A2*K2)/d0;a2=(A0-A1*K+A2*K2)/d0;z1=z2=0;
    }
    // analog (B0+B1 s)/(A0+A1 s): true first order (no pole/zero pair at z = -1)
    void set1(double B0,double B1,double A0,double A1,double fs,double wp) noexcept {
        const double K=warp(fs,wp),d0=A0+A1*K;
        b0=(B0+B1*K)/d0;b1=(B0-B1*K)/d0;b2=0;a1=(A0-A1*K)/d0;a2=0;z1=z2=0;
    }
    // matched 2nd-order low-pass 1/(1+s/(Q w0)+s^2/w0^2) (Vicanek 2016): impulse-invariant poles, |H| matched at DC and w0.
    // Used for U10b: bilinear left 0.2-0.5 dB error near 20 kHz at 44.1/48 kHz x4.
    void setLP2matched(double w0a,double Q,double fs) noexcept {
        const double w=w0a/fs,zeta=0.5/Q,e=std::exp(-zeta*w);
        a1=zeta<=1?-2*e*std::cos(std::sqrt(1-zeta*zeta)*w):-2*e*std::cosh(std::sqrt(zeta*zeta-1)*w);a2=e*e;
        const double A0=(1+a1+a2)*(1+a1+a2),A1=(1-a1+a2)*(1-a1+a2),A2=-4*a2;
        const double s2=std::sin(w/2)*std::sin(w/2),ph0=1-s2,ph1=s2,ph2=4*ph0*ph1;
        const double B0=A0,B1=((A0*ph0+A1*ph1+A2*ph2)*Q*Q-B0*ph0)/ph1;
        b0=0.5*(std::sqrt(B0)+std::sqrt(std::max(B1,0.0)));b1=std::sqrt(B0)-b0;b2=0;z1=z2=0;
    }
};

// U1a DRIVE: G = ((R4+Rb) || R5) / (R3+Ra), P1 linear, Rb = P1*pos (pos 1 = "+" end = max gain [I]).
inline double driveGainFromPosition(double pos) noexcept {
    pos=std::clamp(pos,0.0,1.0);const double rb=P1*pos,ra=P1*(1.0-pos),fb=(R4+rb)*R5/(R4+rb+R5);
    return fb/(R3+ra);
}
inline double driveDbFromPosition(double pos) noexcept {return 20.0*std::log10(driveGainFromPosition(pos));}
inline double drivePositionFromDb(double db) noexcept {           // exact inverse (quadratic in p = R4+Rb)
    const double g=std::pow(10.0,db/20.0),S=R3+R4+P1,B=g*R5+R5-g*S;
    const double p=2.0*g*R5*S/(B+std::sqrt(B*B+4.0*g*g*R5*S));
    return std::clamp((p-R4)/P1,0.0,1.0);
}

// OPA2134 output swing: linear to 0.9*V, then tanh approach to V (C2 at the knee).
inline double rail(double x,double V) noexcept {
    const double t=kRailKnee*V,span=V-t,ax=std::abs(x);
    if(ax<=t)return x;
    const double y=t+span*std::tanh((ax-t)/span);return x<0?-y:y;
}

// Clamp network (prepare time): string voltage at forward string current i >= 0.
inline double vFwd914(double i) noexcept {return kD914N*kVt*std::log1p(i/kD914Is)+kD914Rs*i;}
inline double vFwdZ(double i) noexcept {return kZfN*kVt*std::log1p(i/kZfIs)+kZRs*i;}
inline double vRevZ(double i) noexcept {return kZrVn*std::log1p(i/kZrI0)+kZRs*i;}
inline double stringV(int mode,double i) noexcept {const double v=vFwdZ(i)+vRevZ(i);return mode==1?v+vFwd914(i):v;}
// Solver in "conducting = positive argument" orientation: u > 0 drives forward string current; u < 0 is the
// blocked direction (Mid only: D3 reverse, |I| <= Is(1N914)).
inline double stringNode(int mode,double u) noexcept {
    const double RL=R10+R11,k=1.0+R9/RL,a=u;
    if(a==0)return 0;
    if(a<0){
        if(mode==2)return -stringNode(mode,-a);             // Hi: D3 shorted, symmetric
        double lo=a,hi=0;
        for(int it=0;it<120;++it){const double v=0.5*(lo+hi);
            const double I=kD914Is*std::expm1(v/(kD914N*kVt));
            if((a-v)/R9-I-v/RL>0)lo=v;else hi=v;}
        return 0.5*(lo+hi);
    }
    double lo=std::log(1e-30),hi=std::log(a/R9);           // A = Vs(I)(1+R9/RL) + R9 I, monotone in I
    for(int it=0;it<120;++it){const double m=0.5*(lo+hi);
        if(stringV(mode,std::exp(m))*k+R9*std::exp(m)-a>0)hi=m;else lo=m;}
    return stringV(mode,std::exp(0.5*(lo+hi)));
}
// Node N1: A -> R9 -> N1; N1 -> diode string; N1 -> R10 + C6 + R11 (audio-band load 110k). mode 1 Mid, 2 Hi.
// Sheet 1 [V]: D1 anode at N1, D1/D2 cathode to cathode, D3 1N914 anode at 0 V, cathode at D2 anode.
// Hi (D3 shorted): string conducts both ways. Mid: forward path GND -> D3 -> D2 -> D1(zener) -> N1 exists only for
// A < 0, so Mid clamps the NEGATIVE half of node A (A has input polarity: U1b, U1a invert, U2a non-inverting).
// 0.1.1 fix: 0.1.0 clamped the positive half (D3 read reversed).
inline double nodeN1(int mode,double a) noexcept {return mode==1?-stringNode(1,-a):stringNode(mode,a);}
// Static curve from node A to the point where each SW1 branch rejoins:
// Lo: U3b output (rail(4.03 A)); Hi: U3b output (clamp never lets U3b clip); Mid: U3b input (C6 + U3b + rail follow).
inline double clampCurve(int mode,double a) noexcept {
    const double gU3=1.0+R13/R12,div=R11/(R10+R11);
    if(mode==0)return rail(gU3*a,kRailBufV);
    const double g=div*nodeN1(mode,a);
    return mode==2?rail(gU3*g,kRailBufV):g;
}

// Hermite table + antiderivatives for the base's vdl341 ADAA2 runtime (uniform knots, exact slopes). Built off the audio thread.
template<int N> struct Table {
    double coef[4*N]{},f1[N+1]{},f2[N+1]{};vdl341::Curve curve;
    template<class Fn> void build(const Fn& fn,double lo,double h) noexcept {
        f1[0]=f2[0]=0;double y0=fn(lo),d0=(fn(lo+1e-5)-fn(lo-1e-5))/2e-5;
        for(int i=0;i<N;++i){const double x1=lo+(i+1)*h,y1=fn(x1),d1=(fn(x1+1e-5)-fn(x1-1e-5))/2e-5,dl=(y1-y0)/h;double* q=coef+4*i;
            q[0]=y0;q[1]=d0;q[2]=(3*dl-2*d0-d1)/h;q[3]=(d0+d1-2*dl)/(h*h);
            f1[i+1]=f1[i]+h*(q[0]+h*(q[1]/2+h*(q[2]/3+h*q[3]/4)));
            f2[i+1]=f2[i]+f1[i]*h+h*h*(q[0]/2+h*(q[1]/6+h*(q[2]/12+h*q[3]/20)));y0=y1;d0=d1;}
        curve.init(coef,f1,f2,N,lo,h);
    }
};
// 0.1.1 static curves. Input P = U2a output before its swing limit. U2a swing and the SW1 network act on the same node
// with no memory between them, so stage(m, P) = clampCurve(m, rail(P, kRailOpV)) and one ADAA2 covers both.
// |P| > 24 V: U2a saturated, edge slope ~0 (linear continuation is exact to < 1e-5 V).
// railBuf: U3b/buffer swing for the Mid branch, applied after C6/C7 (input = U3b output demand, |x| <= ~60 V).
struct ClampBank {
    static constexpr int kSeg=768;static constexpr double kLo=-24.0,kH=48.0/kSeg;
    static constexpr int kRailSeg=1024;static constexpr double kRailLo=-64.0,kRailH=128.0/kRailSeg;
    Table<kSeg> stage[kModes];Table<kRailSeg> railBuf;
    ClampBank()=default;
    void build() noexcept {
        for(int m=0;m<kModes;++m)stage[m].build([m](double x){return clampCurve(m,rail(x,kRailOpV));},kLo,kH);
        railBuf.build([](double x){return rail(x,kRailBufV);},kRailLo,kRailH);
    }
private:
    ClampBank(const ClampBank&);ClampBank& operator=(const ClampBank&);   // non-copyable: curves point into own tables
};

// HD1 coil (0.1.3). U2b (R19 -> R20 || 4 x (Rk+Ck)) is the designer's inverse of the coil divider rho(s) = Zc/(Rs+Zc),
// Rs = 5 x 620R: rho(s) = c Zf_inf Y(s), Y = U2b feedback admittance, c = kHeadC [fit, see ModelData]. c = 1 (0.1.2) means
// Zc -> infinity at HF; the hardware (TP3/TP2 = 0.45 at 1 kHz) gives c ~ 0.47: Zc ~ 1 ohm DC, ~25 ohm at 1 kHz, -> c/(1-c) Rs at HF.
// Coil current, normalised to TP2/kRailBufV: h(s) = 1 - rho(s) = (1-c) + c sum_k (Gk/Ginf)/(1+s Rk Ck).
struct CoilCurrent {
    Bq lp[4];double w[4]{},w0=0;
    void prepare(double fs,double c) noexcept {double ginf=1.0/R20;for(double r:kPbR)ginf+=1.0/r;w0=1.0-c;
        for(int k=0;k<4;++k){w[k]=c*(1.0/kPbR[k])/ginf;const double t=kPbR[k]*kPbC[k];lp[k].set1(1,0,1,t,fs,1.0/t);}}
    double run(double x) noexcept {double y=w0*x;for(int k=0;k<4;++k)y+=w[k]*lp[k].run(x);return y;}
};

// T1 (0.1.6): source + primary DCR -> core (L0, cubic saturation) -> secondary DCR -> R1+R2 into U1b virtual ground.
// Returns core voltage. Trapezoidal flux with the tiny cubic term lagged one sample.
struct InputTransformer {
    double phi=0,vp=0,K=0,den=0,gs=0;
    void prepare(double fs) noexcept {K=0.5/fs;gs=1.0/(kSourceOhms+kT1PriDcr);
        den=gs+1.0/(kT1SecDcr+R1+R2)+K/kT1L;phi=vp=0;}
    double run(double x) noexcept {const double v=(x*gs-(phi+K*vp)/kT1L-kT1Cubic*phi*phi*phi)/den;phi+=K*(v+vp);vp=v;return v;}
};

// HD1 core: Prandtl-Ishlinskii with uniform density = Rayleigh law (B = mu_i H +/- hysteresis); returns B(h) - h.
struct CoreHysteresis {
    double p[kCoreBins]{},r[kCoreBins]{},w[kCoreBins]{};
    void prepare() noexcept {double prev=0;
        for(int k=0;k<kCoreBins;++k){
            const double e=kCoreRangeHi*std::pow(kCoreRangeLo/kCoreRangeHi,double(kCoreBins-1-k)/double(kCoreBins-1));
            r[k]=0.5*(prev+e);w[k]=2.0*(e-prev);prev=e;p[k]=0;}}
    double run(double h,double eta) noexcept {double y=0;
        for(int k=0;k<kCoreBins;++k){const double q=std::min(std::max(p[k],h-r[k]),h+r[k]);p[k]=q;y+=w[k]*q;}
        return eta*y;}
};

// U2b feedback network R20 || 4 x (Rk + Ck), TPT nodal solve: zf(x) = Zf(s) x (node voltage for current x).
struct PlaybackNetwork {
    double s[4]{},g[4]{},c[4]{},G0=0,invDen=0;
    void prepare(double fs) noexcept {G0=1.0/R20;double den=G0;
        for(int k=0;k<4;++k){g[k]=1.0/(2.0*fs*kPbC[k]);c[k]=1.0/(kPbR[k]+g[k]);den+=c[k];s[k]=0;}
        invDen=1.0/den;}
    double zf(double x) noexcept {double num=x;for(int k=0;k<4;++k)num+=s[k]*c[k];
        const double v=num*invDen;
        for(int k=0;k<4;++k){const double i=(v-s[k])*c[k];s[k]+=2.0*g[k]*i;}
        return v;}
};
// Core error to U2b output (0.1.3). Coil voltage Vc = Rdc I + Zind(s) (I + n(I)), Zind = Zc - Rdc: the core's B-H error n
// sees the same frequency-dependent (eddy-loss) inductive impedance as the linear flux [I]. U2b output, normalised to the
// flat linear part c*headGain*TP2:  TP3 = c hG [TP2 + kRailBufV A(s) n],  A(s) = 1/(1-rho(s)) - (r0/c) Zf(s)/Zf_inf,
// r0 = Rdc/Rs = rho0/(1-rho0), rho0 = c Zf_inf/R20.  A(0) = 0, A(inf) = 1/(1-c) - r0/c.  Relative distortion = n/h where
// the coil is inductive (independent of c). 1/(1-rho) = Ginf/D(s), D = (1-c)Ginf + sum c Gk/(1+s tau_k): node with
// conductance (1-c)Ginf and four series R-L branches (R = 1/(c Gk), L = tau_k R), trapezoidal companions, current Ginf x.
struct HeadError {
    PlaybackNetwork net;double g[4]{},R[4]{},q[4]{},J[4]{},invDen=0,ginf=0,k2=0;
    void prepare(double fs,double c) noexcept {net.prepare(fs);ginf=1.0/R20;for(double r:kPbR)ginf+=1.0/r;
        double den=(1.0-c)*ginf;
        for(int k=0;k<4;++k){R[k]=kPbR[k]/c;const double L=kPbR[k]*kPbC[k]*R[k];g[k]=1.0/(2.0*fs*L);
            q[k]=1.0/(1.0+R[k]*g[k]);den+=g[k]*q[k];J[k]=0;}
        invDen=1.0/den;const double rho0=c/(R20*ginf),r0=rho0/(1.0-rho0);k2=r0/c*ginf;}
    double run(double x) noexcept {double num=x*ginf;for(int k=0;k<4;++k)num-=J[k]*q[k];
        const double v=num*invDen;
        for(int k=0;k<4;++k){const double i=(g[k]*v+J[k])*q[k],vl=v-R[k]*i;J[k]=i+g[k]*vl;}
        return v-k2*net.zf(x);}
};
}}
