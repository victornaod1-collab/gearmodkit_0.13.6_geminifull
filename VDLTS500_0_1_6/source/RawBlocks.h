// TS500 sound, one channel at 4x host rate. Fixed storage; all coefficients are set in prepare() off the callback.
// Chain (sheets 1-3): T1/U1b -> U1a DRIVE -> U2a pre-emphasis -> SW1 clamp -> U3b -> 5x620R -> HD1 -> U2b playback
//                     -> U10a head bump -> U10b low-pass -> U11a de-emphasis -> U12a/Q1/T2.
// Latency: one ADAA2 per branch + one shared Fir3 = 2 samples at 4x, as assumed by the base PDC (76 host samples).
// 0.1.1 anti-aliasing (no PDC/CPU change): U2a swing folded into the Lo/Hi/Mid static tables; Mid's ADAA2 sits on the hard
// U3b/buffer swing after C6/C7 (the zener clamp is soft and evaluated directly); Fir3 (linear ADAA droop EQ) moved after
// the last nonlinearity (U10a) so its +8 dB near 4x-Nyquist lift no longer drives U10a / the core.
#pragma once
#include <algorithm>
#include <cmath>
#include "ModelData.h"
#include "Ts500Circuit.h"
namespace vdl {
using ts500::ClampBank;
struct RawBlock {
    ts500::Bq dcIn,pre,loC6,loC7,hiC6,hiC7,midC6,midC7,cut[3],boost[3],lp[3],de;
    ts500::InputTransformer t1;ts500::CoilCurrent coil;ts500::CoreHysteresis core;ts500::HeadError headErr;
    const vdl341::Curve* stage[kModes]{};const vdl341::Curve* railBuf=nullptr;vdl341::Adaa2 adaa[kModes];vdl341::Fir3 fir;
    bool coreFit=ts500::kHd1CoreFit;   // target-fit layer switch (HD1 core saturation)
    double coreEta=ts500::kCoreRayleigh,coreSat=ts500::kCoreSatH,headC=ts500::kHeadC,g1b=1,headGain=1,outNorm=1;
    double* tap=nullptr;
    bool on[3]{},bon[3]{},lon[3]{};   // 0.1.5 idle-branch skip: branch runs only while its switch weight > 0   // bench only (tests/bench_jpk.cpp): TP1..TP6 volts; null in the product, no effect on output
    static void clr(ts500::Bq& b) noexcept {b.z1=b.z2=0;}
    void prepare(double fs,const ClampBank& bank) noexcept {
        using namespace ts500;
        t1.prepare(fs);
        const double wHf=2*kPi*18000.0;                        // HF sections prewarped at 18 kHz (min. 20 Hz-20 kHz error)
        const double a=R8*C5,b=R7*C4;pre.set2(1,a+b+R8*C4,a*b,1,a+b,a*b,fs,wHf);
        const double tLo=C6*R11,tMH=C6*(R9+R10+R11);          // C6 loop: Lo fed from A, Mid/Hi via R9+R10
        loC6.set1(0,tLo,1,tLo,fs,0);hiC6.set1(0,tMH,1,tMH,fs,0);midC6.set1(0,tMH,1,tMH,fs,0);
        const double gU3=1+R13/R12,tz=(R12+R13)*C7,tp=R12*C7;  // U3b + C7: unity at DC, 4.03 in band
        loC7.set1(1/gU3,tz/gU3,1,tp,fs,0);hiC7.set1(1/gU3,tz/gU3,1,tp,fs,0);midC7.set1(1,tz,1,tp,fs,0);
        for(int s=0;s<3;++s){                                  // Z = R + 1/(sCs) + R28(1+sCpR27)/(1+sCpR28)
            {const double Cs=kCutCs[s],Cp=kCutCp[s],B1=Cp*R28+Cs*(R26+R28),B2=Cs*Cp*R28*(R26+R27);
             cut[s].set2(1,B1,B2,1,B1+R25*Cs,B2+R25*Cs*Cp*R28,fs,0);}          // Z1/(R25+Z1)
            {const double Cs=kBoostCs[s],Cp=kBoostCp[s],B1=Cp*R28+Cs*(R29+R28),B2=Cs*Cp*R28*(R29+R27);
             boost[s].set2(1,B1+R32*Cs,B2+R32*Cs*Cp*R28,1,B1,B2,fs,0);}        // (R32+Z2)/Z2 (R30=R27, R31=R28)
        }
        {const double t=R33*C35;lp[0].set1(1,0,1,t,fs,wHf);}
        for(int k=1;k<3;++k){const double C2=kLpC2[k],A1=R33*(C35+2*C2),A2=R33*R33*C2*(C38+C35);
            lp[k].setLP2matched(1.0/std::sqrt(A2),std::sqrt(A2)/A1,fs);}
        {const double g=R36/R35,t1=R37*C39;de.set2(g,g*t1,0,1,t1+R36*C40+R36*C39,t1*R36*C40,fs,wHf);}
        for(int k=0;k<3;++k)on[k]=bon[k]=lon[k]=true;
        coil.prepare(fs,headC);core.prepare();headErr.prepare(fs,headC);
        for(int m=0;m<kModes;++m)stage[m]=&bank.stage[m].curve;
        railBuf=&bank.railBuf.curve;
        adaa[0]={};adaa[0].prime(*stage[0],0.0,0.0);adaa[2]={};adaa[2].prime(*stage[2],0.0,0.0);
        adaa[1]={};adaa[1].prime(*railBuf,0.0,0.0);fir={};
        g1b=R60/(kT1SecDcr+R1+R2)*(kT1SecDcr+R1+R2)/(kSourceOhms+kT1PriDcr+kT1SecDcr+R1+R2);   // T1 DCR divider x U1b (mid-band)
        double ginf=1.0/R20;for(double r:kPbR)ginf+=1.0/r;
        headGain=headC/(ginf*R19);                             // U2b gain x coil divider = c Zf_inf/R19 (flat by design)
        coreEta=kCoreRayleigh;
        outNorm=1.0/(kVoltsPerFS*g1b*driveGainFromPosition(0.5)*gU3*headGain*kOutStageGain); // DRIVE centre = 0 dB
    }
    // mw: SW1 weights (Lo, Mid, Hi); bw: head bump (off, 7.5", 15", 30"); lw: low-pass (none, LP1, LP1+LP2)
    float process(float x,float drive,const float* mw,const float* bw,const float* lw,float p2=1.0f) noexcept {
        using namespace ts500;
        double v=t1.run(double(x)*kVoltsPerFS);                // XLR volts -> T1 core voltage (OEP Z3002)
        v=rail(R60/(kT1SecDcr+R1+R2)*v,kRailOpV);              // U1b (T1 secondary DCR + R1+R2 input)
        v=rail(double(drive)*v,kRailOpV);                      // U1a DRIVE (two inversions: polarity kept)
        const double P=pre.run(v);                             // U2a pre-emphasis; its swing limit is inside stage[]
        // 0.1.5: a branch with weight exactly 0 is skipped (bit-identical while no switch moves); on re-entry its filters
        // restart from zero and its ADAA is primed at the current input, inside the switch fade.
        double lo=0,mid=0,hi=0;
        if(mw[0]>0){if(!on[0]){clr(loC6);clr(loC7);adaa[0]={};adaa[0].prime(*stage[0],P,P);on[0]=true;}
            lo=loC7.run(loC6.run(adaa[0].step(*stage[0],P)));}else on[0]=false;
        {const double u=midC7.run(midC6.run(stage[1]->f(P)));     // Mid: C6 removes clamp DC before U3b clips; kept running
            if(mw[1]>0){if(!on[1]){adaa[1]={};adaa[1].prime(*railBuf,u,u);on[1]=true;}   // so its DC state is settled on re-entry
                mid=adaa[1].step(*railBuf,u);}else on[1]=false;}
        if(mw[2]>0){if(!on[2]){clr(hiC6);clr(hiC7);adaa[2]={};adaa[2].prime(*stage[2],P,P);on[2]=true;}
            hi=hiC7.run(hiC6.run(adaa[2].step(*stage[2],P)));}else on[2]=false;
        const double vu2=double(mw[0])*lo+double(mw[1])*mid+double(mw[2])*hi;   // U3b out = TP2
        const double h=coil.run(vu2)/kRailBufV;                   // HD1 current, 1.0 = U3b clip level
        const double m=coreFit?coreSat*std::tanh(h/coreSat):h;   // HD1 core saturation [target-fit, UNVERIFIED]
        const double e=headErr.run((m-h)+(coreEta>0?core.run(m,coreEta):0.0));
        const double pb=headGain*(vu2+kRailBufV*e);               // U2b out = TP3: linear part flat, core error added
        double bump=double(bw[0])*pb;
        for(int s=0;s<3;++s)if(bw[s+1]>0){if(!bon[s]){clr(cut[s]);clr(boost[s]);bon[s]=true;}
            bump+=double(bw[s+1])*boost[s].run(cut[s].run(pb));}else bon[s]=false;
        bump=fir.step((float)rail(bump,kRailOpV));            // U10a, then the ADAA droop EQ (linear)
        double l=0;for(int k=0;k<3;++k)if(lw[k]>0){if(!lon[k]){clr(lp[k]);lon[k]=true;}l+=double(lw[k])*lp[k].run(bump);}else lon[k]=false;   // U10b
        const double tp6=de.run(l);                                // U11a
        if(tap){tap[0]=v;tap[1]=vu2;tap[2]=pb;tap[3]=bump;tap[4]=l;tap[5]=tp6;}
        const double tp7=2.0*double(p2)*tp6;                       // P2 (OUTPUT) + U12a x2
        const double ca=tp7>=0?rail(tp7,kClassAPosV):-rail(-tp7,kClassANegV);   // Q1 / U13 class-A limits
        return float(ca*(kOutStageGain/2.0)*outNorm);          // T2 1:2
    }
};
}
