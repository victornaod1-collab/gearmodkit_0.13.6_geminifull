// Bench reproduction of the TS500 hardware measurements published by the designer (JPK, Sound Skulptor support forum):
//   topic 83  "Testing your TS500"   : XLR output VAC for fixed sine inputs, both pots on 10 (reference unit)
//   topic 134 "level problems"       : TP1..TP7 VAC, 1 kHz 0.4 VAC, 30", SAT -, BIAS right (JPK working unit),
//                                      Christoph's good unit (same unit, 1 kHz and 100 Hz rows)
//   topics 106/112/134               : builders' SAT -/~/+ rows (1 kHz 0.4 VAC) -> Mid/Lo and Hi/Lo ratios
// Criteria were written before the first run (DECISIONS 0.1.3). 10 kHz rows: INFO only (DMM bandwidth, JPK's own caveat).
// The model runs at 192 kHz (4x of 48 kHz) directly on RawBlock; TP7 = 2 x TP6, XLR out = TP7 x 1.878 (JPK 9.2/4.9 V).
#include "DspCore.h"
#include <cmath>
#include <cstdio>
#include <vector>
#include <string>
#include <cstdlib>
using namespace vdl;using namespace vdl::ts500;
static const double PI=3.141592653589793,FS=192000;
static int fails=0;
static double db(double x){return 20*std::log10(x);}
static void gate(bool ok,const char* n,double v,double target,double tol){
    std::printf("%s %-58s model %7.2f  hw %7.2f  tol %.2f\n",ok?"PASS":"FAIL",n,v,target,tol);if(!ok)++fails;}
struct Tp{double tp[6];};                                   // RMS volts at TP1..TP6
static ClampBank bank;static double gC=kHeadC,gHs=kCoreSatH;
static Tp run(double f,double vin,double drive,int mode,int bv,int lv,double eta=kCoreRayleigh){
    RawBlock r;r.headC=gC;r.coreSat=gHs;r.prepare(FS,bank);r.coreEta=eta;double t[6];r.tap=t;
    float mw[3]={0,0,0},bw[4]={0,0,0,0},lw[3]={0,0,0};mw[mode]=1;bw[bv]=1;lw[lv]=1;
    const size_t settle=(size_t)(1.5*FS),per=(size_t)std::llround(FS/f),m=per*(size_t)std::max(1.0,std::floor(0.5*f));
    double acc[6]={};
    for(size_t n=0;n<settle+m;++n){const double x=vin*std::sqrt(2.0)/kVoltsPerFS*std::sin(2*PI*f*double(n)/FS);
        r.process((float)x,(float)drive,mw,bw,lw);if(n>=settle)for(int k=0;k<6;++k)acc[k]+=t[k]*t[k];}
    Tp o;for(int k=0;k<6;++k)o.tp[k]=std::sqrt(acc[k]/double(m));return o;
}
static const double kT2=9.2/4.9;                             // XLR out / TP7, JPK unit (T2 + 1k R43 + DMM)
static double outV(const Tp& t){return 2.0*t.tp[5]*kT2;}
int main(int argc,char** argv){
    const double eta=argc>1?std::atof(argv[1]):kCoreRayleigh;
    bank.build();
    if(argc>3)gHs=std::atof(argv[3]);
    if(argc>2&&std::string(argv[2])=="fit3"){   // 0.1.4: Hs on tilt + SAT Mid/Lo + Hi/Lo (5-unit means), c nested on JPK row
        const double g1=R60/(kSourceOhms+kT1PriDcr+kT1SecDcr+R1+R2),dJ0=1.4/(0.4*g1),tJ=db(2.7/6.0),tTilt=db(0.97/2.08)-db(2.3/5.1);
        const double rows[5][3]={{9.2,7.4,7.1},{10.38,8.33,7.63},{10.84,8.58,7.86},{8.1,6.5,6.3},{10.9,8.7,8.1}};
        double mm=0,mh=0;for(auto& r:rows){mm+=db(r[1]/r[0])/5;mh+=db(r[2]/r[0])/5;}
        auto fitC=[&](){double lo=0.05,hi=1.0;for(int it=0;it<30;++it){gC=0.5*(lo+hi);const Tp t=run(1000,0.4,dJ0,0,0,0,eta);
            if(db(t.tp[2]/t.tp[1])>tJ)hi=gC;else lo=gC;}gC=0.5*(lo+hi);};
        auto cost=[&](double& e1,double& e2,double& e3){fitC();
            const Tp c1=run(1000,0.4,1.15/(0.4*g1),0,0,0,eta),c2=run(100,0.4,0.52/(0.4*g1),0,0,0,eta);
            e1=db(c2.tp[2]/c2.tp[1])-db(c1.tp[2]/c1.tp[1])-tTilt;
            const Tp a=run(1000,0.4,dJ0,0,0,0,eta),b=run(1000,0.4,dJ0,1,0,0,eta),c=run(1000,0.4,dJ0,2,0,0,eta);
            e2=db(b.tp[5]/a.tp[5])-mm;e3=db(c.tp[5]/a.tp[5])-mh;return e1*e1+e2*e2+e3*e3;};
        double best=1e9,bh=0;double e1,e2,e3;
        for(double lh=std::log(0.5);lh<=std::log(64.0)+1e-9;lh+=std::log(64.0/0.5)/28){gHs=std::exp(lh);const double J=cost(e1,e2,e3);
            std::printf("Hs %8.3f c %.4f tilt %+.3f mid %+.3f hi %+.3f J %.4f\n",gHs,gC,e1,e2,e3,J);if(J<best){best=J;bh=gHs;}}
        gHs=1e9;std::printf("linear: J %.4f\n",cost(e1,e2,e3));
        double lo=std::log(bh)-0.2,hi=std::log(bh)+0.2;for(int it=0;it<20;++it){const double m1=lo+(hi-lo)/3,m2=hi-(hi-lo)/3;
            gHs=std::exp(m1);const double J1=cost(e1,e2,e3);gHs=std::exp(m2);const double J2=cost(e1,e2,e3);if(J1<J2)hi=m2;else lo=m1;}
        gHs=std::exp(0.5*(lo+hi));const double J=cost(e1,e2,e3);
        std::printf("FIT3 Hs %.4f c %.4f  tilt %+.3f mid %+.3f hi %+.3f J %.4f\n",gHs,gC,e1,e2,e3,J);return 0;}
    if(argc>2&&std::string(argv[2])=="fit2"){   // 0.1.3 correction: Hs from Christoph tilt (+0.29 dB), c nested on JPK row
        const double g1=R60/(kSourceOhms+kT1PriDcr+kT1SecDcr+R1+R2),dJ0=1.4/(0.4*g1),tJ=db(2.7/6.0),tTilt=db(0.97/2.08)-db(2.3/5.1);
        auto fitC=[&](){double lo=0.05,hi=1.0;for(int it=0;it<36;++it){gC=0.5*(lo+hi);const Tp t=run(1000,0.4,dJ0,0,0,0,eta);
            if(db(t.tp[2]/t.tp[1])>tJ)hi=gC;else lo=gC;}gC=0.5*(lo+hi);};
        auto tilt=[&](){const Tp c1=run(1000,0.4,1.15/(0.4*g1),0,0,0,eta),c2=run(100,0.4,0.52/(0.4*g1),0,0,0,eta);
            return db(c2.tp[2]/c2.tp[1])-db(c1.tp[2]/c1.tp[1]);};
        double lh=std::log(0.3),hh=std::log(50.0);   // tilt decreases as Hs grows
        for(int it=0;it<30;++it){gHs=std::exp(0.5*(lh+hh));fitC();if(tilt()>tTilt)lh=std::log(gHs);else hh=std::log(gHs);}
        gHs=std::exp(0.5*(lh+hh));fitC();std::printf("FIT2 eta %.3f Hs %.4f c %.4f tilt %+.3f (hw %+.3f)\n",eta,gHs,gC,tilt(),tTilt);return 0;}
    if(argc>2&&std::string(argv[2])=="fit"){   // one-parameter fit of kHeadC on the JPK TP3/TP2 row only (bisection, 0<c<1)
        const double dJ0=1.4/(0.4*R60/(kSourceOhms+kT1PriDcr+kT1SecDcr+R1+R2)),target=db(2.7/6.0);double lo=0.05,hi=1.0;
        for(int it=0;it<40;++it){gC=0.5*(lo+hi);const Tp t=run(1000,0.4,dJ0,0,0,0,eta);if(db(t.tp[2]/t.tp[1])>target)hi=gC;else lo=gC;}
        gC=0.5*(lo+hi);std::printf("FIT kHeadC = %.4f\n",gC);
        if(argc>3){const Tp c1=run(1000,0.4,1.15/(0.4*R60/(kSourceOhms+kT1PriDcr+kT1SecDcr+R1+R2)),0,0,0,eta),c2=run(100,0.4,0.52/(0.4*R60/(kSourceOhms+kT1PriDcr+kT1SecDcr+R1+R2)),0,0,0,eta);
            std::printf("eta %.3f c %.4f tilt %+.2f (hw +0.29)  C1k %.2f (hw -6.92) C100 %.2f (hw -6.63)\n",eta,gC,
                db(c2.tp[2]/c2.tp[1])-db(c1.tp[2]/c1.tp[1]),db(c1.tp[2]/c1.tp[1]),db(c2.tp[2]/c2.tp[1]));}
        return 0;}
    const double g1b=R60/(kSourceOhms+kT1PriDcr+kT1SecDcr+R1+R2);   // T1 (Z3002) DCR divider x U1b since 0.1.6
    // JPK unit: TP1 = 1.4 VAC for 0.4 VAC in (DRIVE on 10). Network max would give 4.94 x; measured 3.5 x incl. T1 and pot tolerance.
    const double dJ=1.4/(0.4*g1b);
    std::printf("bench_jpk  eta=%.3f  DRIVE gain used %.3f (network max %.3f)\n",eta,dJ,driveGainFromPosition(1.0));
    // ---- G2: TP chain at 1 kHz 0.4 VAC, Lo, 30", BIAS right (topic 134, JPK unit)
    const Tp a=run(1000,0.4,dJ,0,0,0,eta);
    std::printf("INFO JPK 1k TP1..TP6 model: %.3f %.3f %.3f %.3f %.3f %.3f | hw 1.4 6.0 2.7 2.7 2.7 2.5\n",a.tp[0],a.tp[1],a.tp[2],a.tp[3],a.tp[4],a.tp[5]);
    gate(std::abs(db(a.tp[1]/a.tp[0])-db(6.0/1.4))<=0.5,"TP2/TP1 1 kHz (pre-emphasis x U3b) dB",db(a.tp[1]/a.tp[0]),db(6.0/1.4),0.5);
    gate(std::abs(db(a.tp[2]/a.tp[1])-db(2.7/6.0))<=0.5,"[fit c] TP3/TP2 1 kHz (HD1 + U2b) dB, JPK unit",db(a.tp[2]/a.tp[1]),db(2.7/6.0),0.5);
    gate(std::abs(db(a.tp[5]/a.tp[2])-db(2.5/2.7))<=0.5,"TP6/TP3 1 kHz (de-emphasis) dB",db(a.tp[5]/a.tp[2]),db(2.5/2.7),0.5);
    // Christoph good unit, same unit both rows: 1 kHz (TP1 1.15, TP2 5.1, TP3 2.3) and 100 Hz (TP1 0.52, TP2 2.08, TP3 0.97)
    {const Tp c1=run(1000,0.4,1.15/(0.4*g1b),0,0,0,eta);const Tp c2=run(100,0.4,0.52/(0.4*g1b),0,0,0,eta);
     gate(std::abs(db(c1.tp[2]/c1.tp[1])-db(2.3/5.1))<=0.5,"[held-out] TP3/TP2 1 kHz, Christoph unit, dB",db(c1.tp[2]/c1.tp[1]),db(2.3/5.1),0.5);
     gate(std::abs(db(c2.tp[2]/c2.tp[1])-db(0.97/2.08))<=0.5,"[fit Hs] TP3/TP2 100 Hz, Christoph unit, dB",db(c2.tp[2]/c2.tp[1]),db(0.97/2.08),0.5);
     gate(std::abs(db(c2.tp[1]/c2.tp[0])-db(2.08/0.52))<=0.5,"TP2/TP1 100 Hz [Christoph good unit] dB",db(c2.tp[1]/c2.tp[0]),db(2.08/0.52),0.5);
     std::printf("INFO HD1 tilt TP3/TP2 100 Hz - 1 kHz: model %+.2f dB, hw %+.2f dB\n",db(c2.tp[2]/c2.tp[1])-db(c1.tp[2]/c1.tp[1]),db(0.97/2.08)-db(2.3/5.1));}
    // ---- G1: SAT ratios at 1 kHz 0.4 VAC, BIAS right (topic 83 + builders). Builder mean of Mid/Lo, Hi/Lo.
    const double lo=outV(a),mid=outV(run(1000,0.4,dJ,1,0,0,eta)),hi=outV(run(1000,0.4,dJ,2,0,0,eta));
    std::printf("INFO 1k 0.4 VAC out Lo/Mid/Hi: model %.2f %.2f %.2f V | JPK 9.2 7.4 7.1 V\n",lo,mid,hi);
    // rows (Lo,Mid,Hi): JPK 9.2/7.4/7.1, Carlos 10.38/8.33/7.63, Buff 10.84/8.58/7.86, Christoph good 8.1/6.5/6.3, bad 10.9/8.7/8.1
    const double rows[5][3]={{9.2,7.4,7.1},{10.38,8.33,7.63},{10.84,8.58,7.86},{8.1,6.5,6.3},{10.9,8.7,8.1}};
    double mm=0,mh=0;for(auto& r:rows){mm+=db(r[1]/r[0])/5;mh+=db(r[2]/r[0])/5;}
    gate(std::abs(db(mid/lo)-mm)<=0.5,"[fit Hs] SAT Mid/Lo 1 kHz dB (5 units mean)",db(mid/lo),mm,0.5);
    gate(std::abs(db(hi/lo)-mh)<=0.5,"[fit Hs] SAT Hi/Lo 1 kHz dB (5 units mean)",db(hi/lo),mh,0.5);
    std::printf("INFO JPK unit only: Mid/Lo hw %.2f, Hi/Lo hw %.2f dB\n",db(7.4/9.2),db(7.1/9.2));
    // ---- G3: LF table, 0.25 VAC, SAT -, BIAS centre (bump only); 80 Hz BIAS right. Absolute volts, same DRIVE as 1 kHz row.
    struct P{double f;int speed;int eq;double hw;const char* n;};
    const P lf[]={{40,0,1,9.4,"40 Hz 7.5\""},{40,1,1,8.5,"40 Hz 15\""},{40,2,1,7.5,"40 Hz 30\""},
                  {60,0,1,7.5,"60 Hz 7.5\""},{60,1,1,9.3,"60 Hz 15\""},{60,2,1,8.7,"60 Hz 30\""},
                  {80,0,1,5.4,"80 Hz 7.5\""},{80,1,1,7.9,"80 Hz 15\""},{80,2,1,9.3,"80 Hz 30\""},{80,1,2,6.1,"80 Hz BIAS right"}};
    double d[10],off=0;
    for(int i=0;i<10;++i){const P& p=lf[i];const Tp t=run(p.f,0.25,dJ,0,bumpVariant(p.speed,p.eq),lpVariant(p.speed,p.eq),eta);
        d[i]=db(outV(t))-db(p.hw);off+=d[i]/10;}
    gate(std::abs(off)<=1.0,"[held-out] LF table absolute offset (same DRIVE as 1 kHz row) dB",off,0,1.0);
    for(int i=0;i<10;++i){char n[80];std::snprintf(n,sizeof n,"LF %s residual after common offset, dB",lf[i].n);gate(std::abs(d[i]-off)<=1.0,n,d[i]-off,0,1.0);}
    // ---- 10 kHz rows, INFO only
    const P hf[]={{10000,0,0,2.5,"10k 7.5\" BIAS left"},{10000,1,0,4.1,"10k 15\" BIAS left"},{10000,2,0,5.1,"10k 30\" BIAS left"},{10000,0,2,5.1,"10k 7.5\" BIAS right"}};
    for(const P& p:hf){const Tp t=run(p.f,0.25,dJ,0,bumpVariant(p.speed,p.eq),lpVariant(p.speed,p.eq),eta);
        char n[80];std::snprintf(n,sizeof n,"[held-out] %s absolute dB (DMM 10 kHz caveat)",p.n);gate(std::abs(db(outV(t)/p.hw))<=1.0,n,db(outV(t)/p.hw),0,1.0);}
    std::printf("RESULT %s (%d gate failures)\n",fails?"FAIL":"PASS",fails);
    return fails?1:0;
}
