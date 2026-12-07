// TS500 product test. PASS/FAIL = implementation checks only (tolerances are PROPOSED, not approved gates).
// INFO lines = measured behaviour of this model; they are not hardware matching (no TS500 data exists).
#include "DspCore.h"
#include <chrono>
#include <complex>
#include <cstdio>
#include <memory>
#include <random>
#include <vector>
using cd=std::complex<double>;
using namespace vdl::ts500;
static int fails=0;
static const double PI=3.141592653589793;
static void check(bool ok,const char* n,double v,const char* u){std::printf("%s %-62s %10.4f %s\n",ok?"PASS":"FAIL",n,v,u);if(!ok)++fails;}
static void info(const char* n,double v,const char* u){std::printf("INFO %-62s %10.4f %s\n",n,v,u);}
static double db(double x){return 20*std::log10(std::max(x,1e-300));}

// ---------- analog reference from component values (independent complex-impedance code path)
static double driveG(double pos){const double rb=P1*pos,ra=P1*(1-pos);return((R4+rb)*R5/(R4+rb+R5))/(R3+ra);}
static double headG(){double g=1/R20;for(double r:kPbR)g+=1/r;return kHeadC/(g*R19);}
static double g1(){return R60/(kSourceOhms+kT1PriDcr+kT1SecDcr+R1+R2);}
static double gRef(){return g1()*driveG(0.5)*(1+R13/R12)*headG()*kOutStageGain;}
static cd analogH(double f,int mode,int speed,int eq,double pos=0.5){
    const cd s(0,2*PI*f);const double gs=1/(kSourceOhms+kT1PriDcr),gl=1/(kT1SecDcr+R1+R2);
    cd H=gs/(gs+gl+1.0/(s*kT1L))*R60*gl*driveG(pos);   // T1 linear (Z3002) + U1b
    H*=1.0+(1.0/(1.0/R8+s*C5))/(R7+1.0/(s*C4));
    H*=mode==0?R11/(R11+1.0/(s*C6)):R11/(R9+R10+R11+1.0/(s*C6));
    H*=1.0+R13/(R12+1.0/(s*C7));H*=headG();
    if(eq!=2){const cd Z1=R26+1.0/(s*kCutCs[speed])+R28*(1.0+s*kCutCp[speed]*R27)/(1.0+s*kCutCp[speed]*R28);
        const cd Z2=R29+1.0/(s*kBoostCs[speed])+R28*(1.0+s*kBoostCp[speed]*R27)/(1.0+s*kBoostCp[speed]*R28);
        H*=Z1/(R25+Z1)*(R32+Z2)/Z2;}
    const double C2=eq==0?kLpC2[speed==0?2:(speed==1?1:0)]:0.0,R=R33;   // Sallen-Key nodal solve
    H*=(1.0/R)/((1.0+s*R*C2)*(2.0/R+s*(C38+C35))-1.0/R-s*C38);
    H*=(1.0/(1.0/R36+1.0/(R37+1.0/(s*C39))+s*C40))/R35*kOutStageGain;
    return H/gRef();
}
// ---------- engine helpers
struct Run{std::unique_ptr<vdl::Engine> e;double sr;vdl::Targets t;
    Run(double rate,int mode,int speed,int eq,float driveDb,double core=1.0):e(new vdl::Engine),sr(rate){   // core 0 = HD1 core off
        e->prepare(rate);t.driveDb=driveDb;t.mode=mode;t.speed=speed;t.eq=eq;
        if(core==0)for(auto& v:e->voices){v.raw.coreEta=0;v.raw.coreSat=1e9;}}
    void go(std::vector<float>& x){for(size_t i=0;i<x.size();i+=512){float* p=x.data()+i;int n=(int)std::min<size_t>(512,x.size()-i);e->process(&p,1,n,t);}}
};
static float centreDb(){return (float)driveDbFromPosition(0.5);}
static cd lockin(const std::vector<float>& y,size_t from,size_t m,double f,double sr){
    cd a=0;for(size_t n=0;n<m;++n){const double ph=2*PI*f*double(from+n)/sr;a+=double(y[from+n])*cd(std::cos(ph),-std::sin(ph));}
    return a*(2.0/double(m));}
struct Harm{double h1,h2,h3;};
static Harm sine(double sr,int mode,int speed,int eq,float driveDb,double f,double dbfs,double core=1.0){
    Run r(sr,mode,speed,eq,driveDb,core);const size_t settle=(size_t)(0.6*sr),m=(size_t)(0.5*sr);
    std::vector<float> x(settle+m);const double a=std::pow(10.0,dbfs/20);
    for(size_t n=0;n<x.size();++n)x[n]=(float)(a*std::sin(2*PI*f*double(n)/sr));
    r.go(x);return{std::abs(lockin(x,settle,m,f,sr)),std::abs(lockin(x,settle,m,2*f,sr)),std::abs(lockin(x,settle,m,3*f,sr))};
}
static double transportDb(double f,double sr){
    vdl::Up2<2*vdl::kAM+2,vdl::kAM> upA{vdl::kAE};vdl::Up2<2*vdl::kBM+2,vdl::kBM> upB{vdl::kBE};
    vdl::Down2<2*vdl::kBM+2,vdl::kBM> dnB{vdl::kBE};vdl::Down2<2*vdl::kAM+2,vdl::kAM> dnA{vdl::kAE};
    const size_t N=4096;cd H=0;const double w=2*PI*f/sr;
    for(size_t n=0;n<N;++n){float a,b,s[4];upA.process(n==0?1.0f:0.0f,a,b);upB.process(a,s[0],s[1]);upB.process(b,s[2],s[3]);
        const float b0=dnB.process(s[0],s[1]),b1=dnB.process(s[2],s[3]);   // sequenced, as in Voice
        const float y=dnA.process(b0,b1);H+=double(y)*cd(std::cos(w*n),-std::sin(w*n));}
    return db(std::abs(H));}
static void fft(std::vector<cd>& a){const size_t n=a.size();
    for(size_t i=1,j=0;i<n;++i){size_t bit=n>>1;for(;j&bit;bit>>=1)j^=bit;j^=bit;if(i<j)std::swap(a[i],a[j]);}
    for(size_t len=2;len<=n;len<<=1){const double an=-2*PI/double(len);
        for(size_t i=0;i<n;i+=len)for(size_t j=0;j<len/2;++j){const cd w(std::cos(an*j),std::sin(an*j)),u=a[i+j],v=a[i+j+len/2]*w;a[i+j]=u+v;a[i+j+len/2]=u-v;}}}

int main(){
    char name[160];
    // 1) DRIVE network law
    check(std::abs(driveDbFromPosition(0)-kDriveMinDb)<1e-3,"DRIVE min = network end point (kDriveMinDb)",driveDbFromPosition(0),"dB");
    check(std::abs(driveDbFromPosition(1)-kDriveMaxDb)<1e-3,"DRIVE max = network end point (kDriveMaxDb)",driveDbFromPosition(1),"dB");
    double rt=0;for(int i=0;i<=100;++i){const double p=i/100.0;rt=std::max(rt,std::abs(drivePositionFromDb(driveDbFromPosition(p))-p));}
    check(rt<1e-9,"DRIVE inverse round trip, max |pos error|",rt,"");
    for(double p:{0.25,0.5,0.75}){std::snprintf(name,sizeof name,"DRIVE law at rotation %.2f",p);info(name,driveDbFromPosition(p),"dB");}

    // 2) unit checks of the HD1 network pieces vs closed form (fs = 192 kHz), 0.1.3 coil model with c = kHeadC
    {double eA=0,eF=0;const double c=kHeadC;for(double f:{20.,50.,100.,300.,1000.,3000.,10000.}){
        HeadError he;he.prepare(192000,c);CoilCurrent cc;cc.prepare(192000,c);
        const size_t N=192000;std::vector<float> ya(N),yf(N);
        for(size_t n=0;n<N;++n){const double x=std::sin(2*PI*f*double(n)/192000);ya[n]=(float)he.run(x);yf[n]=(float)cc.run(x);}
        const cd s(0,2*PI*f);cd Y=1.0/R20;double ginf=1/R20;for(int k=0;k<4;++k){Y+=s*kPbC[k]/(1.0+s*kPbR[k]*kPbC[k]);ginf+=1/kPbR[k];}
        const cd rho=c*Y/ginf;const double rho0=c/(R20*ginf),r0=rho0/(1-rho0);
        const cd A=1.0/(1.0-rho)-(r0/c)*ginf/Y,F=1.0-rho;
        eA=std::max(eA,std::abs(db(std::abs(lockin(ya,96000,96000,f,192000)))-db(std::abs(A))));
        eF=std::max(eF,std::abs(db(std::abs(lockin(yf,96000,96000,f,192000)))-db(std::abs(F))));}
     check(eA<0.1,"HeadError A(s) vs closed form, 20 Hz-10 kHz",eA,"dB max");
     check(eF<0.1,"CoilCurrent 1-rho(s) vs closed form, 20 Hz-10 kHz",eF,"dB max");}

    // 3) linear response: digital chain (core off, -60 dBFS impulse) vs analog prototype
    const double freqs[]={20,31.5,45,63,80,100,140,200,315,500,1000,2000,3150,5000,8000,10000,12500,16000,20000};
    struct Combo{int speed,eq;const char* n;};
    const Combo combos[]={{1,2,"EQ+ (full corr)"},{0,1,"EQ~ 7.5\""},{1,1,"EQ~ 15\""},{2,1,"EQ~ 30\""},{0,0,"EQ- 7.5\""},{1,0,"EQ- 15\""},{2,0,"EQ- 30\""}};
    auto linErr=[&](double sr,int mode,int speed,int eq,double& g1k){
        Run r(sr,mode,speed,eq,centreDb(),0.0);const size_t N=1<<18;std::vector<float> x(N,0.0f);const double amp=1e-3;x[0]=(float)amp;r.go(x);
        double worst=0,wf=0,raw=0;for(double f:freqs){cd H=0;const double w=2*PI*f/sr;for(size_t n=0;n<N;++n)H+=double(x[n])*cd(std::cos(w*n),-std::sin(w*n));
            const double d0=db(std::abs(H)/amp)-db(std::abs(analogH(f,mode,speed,eq))),d=d0-transportDb(f,sr);
            raw=std::max(raw,std::abs(d0));if(std::abs(d)>worst){worst=std::abs(d);wf=f;}if(f==1000)g1k=db(std::abs(H)/amp);}
        std::printf("INFO   raw max %.3f dB (incl. base transport); model-only worst at %.0f Hz\n",raw,wf);
        return worst;};
    double g1kLo=0,g1kMid=0,g1kHi=0;
    for(const auto& c:combos){double g;const double e=linErr(48000,0,c.speed,c.eq,g);if(c.eq==2)g1kLo=g;
        std::snprintf(name,sizeof name,"Linear vs analog @48k, Lo, %s (model only)",c.n);check(e<0.3,name,e,"dB max");}
    for(double sr:{44100.,96000.}){double g;const double e=linErr(sr,0,1,0,g);
        std::snprintf(name,sizeof name,"Linear vs analog @%.1fk, Lo, EQ- 15\" (model only)",sr/1000);check(e<0.3,name,e,"dB max");}
    for(double sr:{44100.,48000.}){std::snprintf(name,sizeof name,"Base transport (halfband up/down) at 20 kHz, %.1fk",sr/1000);info(name,transportDb(20000,sr),"dB");}
    linErr(48000,1,1,2,g1kMid);linErr(48000,2,1,2,g1kHi);
    info("Small-signal 1 kHz gain, Lo, DRIVE centre, EQ+",g1kLo,"dB");
    check(std::abs(g1kMid-g1kLo-db(R11/(R9+R10+R11)))<0.02,"Mid small-signal offset = R11/(R9+R10+R11)",g1kMid-g1kLo,"dB");
    check(std::abs(g1kHi-g1kLo-db(R11/(R9+R10+R11)))<0.02,"Hi small-signal offset = R11/(R9+R10+R11)",g1kHi-g1kLo,"dB");

    // 4) analog features of the schematic EQ (reference model)
    const char* sp[]={"7.5\"","15\"","30\""};
    for(int s=0;s<3;++s){double fmx=0,gmx=-99,fmn=0,gmn=99;
        for(double f=10;f<2000;f*=1.002){const double g=db(std::abs(analogH(f,0,s,1)/analogH(f,0,s,2)));if(g>gmx){gmx=g;fmx=f;}if(g<gmn){gmn=g;fmn=f;}}
        std::snprintf(name,sizeof name,"Head bump %s: peak %.1f Hz",sp[s],fmx);info(name,gmx,"dB");
        std::snprintf(name,sizeof name,"Head bump %s: dip  %.1f Hz",sp[s],fmn);info(name,gmn,"dB");}
    for(int s=0;s<3;++s){const double g1=db(std::abs(analogH(1000,0,s,0)/analogH(1000,0,s,1)));double f3=0;
        for(double f=1000;f<60000;f*=1.001)if(db(std::abs(analogH(f,0,s,0)/analogH(f,0,s,1)))<g1-3){f3=f;break;}
        std::snprintf(name,sizeof name,"EQ- low-pass %s: -3 dB frequency (0 = none below 60 kHz)",sp[s]);info(name,f3,"Hz");}

    // 5) static clamp curve (node A volts -> U3b input / output volts)
    for(double a:{0.5,1.0,2.0,4.0,8.0}){std::snprintf(name,sizeof name,"Hi  N1 voltage at A=%+.1f V (U3b out = 3.66 x)",a);info(name,nodeN1(2,a),"V");}
    for(double a:{0.5,1.0,2.0,4.0,8.0}){std::snprintf(name,sizeof name,"Mid N1 voltage at A=%+.1f V",-a);info(name,nodeN1(1,-a),"V");}
    // sheet 1: D3 anode at 0 V -> Mid string conducts only for A < 0 (0.1.1 fix); A > 0 = R9/(R10+R11) divider only
    check(nodeN1(1,-8.0)>-3.5&&std::abs(nodeN1(1,8.0)-8.0*(R10+R11)/(R9+R10+R11))<1e-3,"Mid clamp polarity: A=-8 V clamped, A=+8 V linear divider",nodeN1(1,-8.0),"V");
    {const double a=6.5*std::sqrt(2.0)/(kVoltsPerFS*g1()*driveG(0.5)*std::abs(1.0+(1.0/(1.0/R8+cd(0,2*PI*1000)*C5))/(R7+1.0/(cd(0,2*PI*1000)*C4)))*(1+R13/R12));
     info("Input for TP2 = 6.5 VAC @1 kHz (setup-guide point), DRIVE centre, Lo",db(a),"dBFS pk");}

    // 6) harmonics / compression vs level (EQ+, 15", DRIVE centre, core placeholder on)
    const char* mn[]={"Lo","Mid","Hi"};
    for(int m=0;m<3;++m)for(double f:{100.,1000.}){const Harm ref=sine(48000,m,1,2,centreDb(),f,-40);
        for(double L:{-30.,-20.,-15.,-10.,-6.,-3.}){const Harm h=sine(48000,m,1,2,centreDb(),f,L);
            std::printf("INFO %-4s %5.0f Hz in %+5.1f dBFS: gain change %+6.2f dB  H2 %7.1f dB  H3 %7.1f dB\n",mn[m],f,L,
                db(h.h1)-L-(db(ref.h1)+40),db(h.h2/h.h1),db(h.h3/h.h1));}}

    // 7) HD1 core contribution at TP2 = 6.5 VAC (Lo, EQ+): core saturation (0.1.3) vs core off
    for(double f:{100.,1000.,5000.}){const cd pre=1.0+(1.0/(1.0/R8+cd(0,2*PI*f)*C5))/(R7+1.0/(cd(0,2*PI*f)*C4));
        const double a=6.5*std::sqrt(2.0)/(kVoltsPerFS*g1()*driveG(0.5)*std::abs(pre)*(1+R13/R12)),L=db(a);
        const Harm on=sine(48000,0,1,2,centreDb(),f,L),off=sine(48000,0,1,2,centreDb(),f,L,0.0);
        std::printf("INFO core %5.0f Hz @TP2 6.5 VAC: H3 on %7.1f dB / off %7.1f dB, fundamental on-off %+5.2f dB\n",f,db(on.h3/on.h1),db(off.h3/off.h1),db(on.h1/off.h1));}

    // 8) frequency-dependent limiting (EQ+, DRIVE centre): fundamental gain change vs -40 dBFS
    for(int m:{0,2})for(double L:{-30.,-20.,-15.,-10.,-6.}){double g[2];int i=0;
        for(double f:{100.,10000.}){const Harm r0=sine(48000,m,1,2,centreDb(),f,-40),h=sine(48000,m,1,2,centreDb(),f,L);g[i++]=db(h.h1)-L-(db(r0.h1)+40);}
        std::printf("INFO limiting %-3s in %+5.1f dBFS: 100 Hz %+6.2f dB, 10 kHz %+6.2f dB\n",mn[m],L,g[0],g[1]);}

    // 7b) class-A output stage (0.1.4): H2 vs level at DRIVE max, output 0 dB (P2 max) and -12 dB (P2 down), Lo, EQ+, 100 Hz
    for(float od:{0.0f,-12.0f})for(double L:{-30.,-20.,-15.,-10.}){Run r(48000,0,1,2,kDriveMaxDb);r.t.outputDb=od;
        const size_t settle=28800,m=24000;std::vector<float> x(settle+m);const double a=std::pow(10.0,L/20);
        for(size_t n=0;n<x.size();++n)x[n]=(float)(a*std::sin(2*PI*100*double(n)/48000));r.go(x);
        const double h1=std::abs(lockin(x,settle,m,100,48000)),h2=std::abs(lockin(x,settle,m,200,48000)),h3=std::abs(lockin(x,settle,m,300,48000));
        std::printf("INFO classA output %+5.1f dB, DRIVE max, in %+5.1f dBFS 100 Hz: H2 %7.1f dB  H3 %7.1f dB\n",od,L,db(h2/h1),db(h3/h1));}

    // 9) aliasing at 48 kHz, DRIVE max, -6 dBFS, EQ+: non-harmonic in-band power re fundamental
    for(float drv:{centreDb(),kDriveMaxDb})for(double lev:{-12.,-6.})for(int bin:{4780,10240})for(int m=0;m<3;++m){
        if(drv==kDriveMaxDb&&lev==-12.){continue;}const size_t N=32768,settle=48000;const double f0=bin*48000.0/N;
        Run r(48000,m,1,2,drv);std::vector<float> x(settle+N);const double amp=std::pow(10.0,lev/20);
        for(size_t n=0;n<x.size();++n)x[n]=(float)(amp*std::sin(2*PI*f0*double(n)/48000));
        r.go(x);std::vector<cd> X(N);for(size_t n=0;n<N;++n){const double t=2*PI*double(n)/N;
            X[n]=double(x[settle+n])*(0.35875-0.48829*std::cos(t)+0.14128*std::cos(2*t)-0.01168*std::cos(3*t));}
        fft(X);double pf=0,pn=0,pk=0;
        for(size_t b=14;b<N/2;++b){const double p=std::norm(X[b]);bool harm=false;
            for(size_t h=1;h*bin<N/2;++h)if((size_t)std::llabs((long long)b-(long long)(h*bin))<=8)harm=true;
            if((size_t)std::llabs((long long)b-bin)<=8)pf+=p;else if(!harm){pn+=p;pk=std::max(pk,p);}}
        std::printf("INFO alias %-3s f0 %7.1f Hz DRIVE %+5.1f dB in %+5.1f dBFS: non-harmonic total %7.1f dB, worst bin %7.1f dB re fund\n",
            mn[m],f0,drv,lev,10*std::log10(std::max(pn,1e-300)/pf),10*std::log10(std::max(pk,1e-300)/pf));}

    // 10) switch transitions (1 kHz, -20 dBFS): max |dy| 30 ms after vs before each switch
    {Run r(48000,0,1,0,centreDb());const int seg=512*47;std::vector<float> y(4*seg);double ph=0;
     auto blockRun=[&](int from){for(int i=from;i<from+seg;i+=512){float* p=y.data()+i;for(int k=0;k<512;++k){p[k]=(float)(0.1*std::sin(ph));ph+=2*PI*1000/48000;}r.e->process(&p,1,512,r.t);}};
     blockRun(0);r.t.speed=0;blockRun(seg);r.t.eq=2;blockRun(2*seg);r.t.mode=2;blockRun(3*seg);
     const char* sw[]={"speed 15->7.5 (EQ-)","EQ- -> EQ+","mode Lo -> Hi"};
     for(int k=1;k<4;++k){double b=0,a=0;for(int i=k*seg-1440;i<k*seg;++i)b=std::max(b,(double)std::abs(y[i]-y[i-1]));
        for(int i=k*seg;i<k*seg+1440;++i)a=std::max(a,(double)std::abs(y[i]-y[i-1]));
        std::snprintf(name,sizeof name,"Switch %s: max |dy| after/before",sw[k-1]);info(name,db(a/b),"dB");}}

    // 11) robustness: random automation, rates, block sizes, invalid input -> finite output
    {std::mt19937 rng(7);std::uniform_real_distribution<float> u(-1,1);bool ok=true;
     for(double sr:{44100.,48000.,96000.,192000.}){auto e=std::make_unique<vdl::Engine>();e->prepare(sr);std::vector<float> l(8193),rr(8193);
        for(int size:{1,17,64,257,8193})for(int b=0;b<12;++b){
            for(int i=0;i<size;++i){l[i]=u(rng);rr[i]=(i%97==5)?NAN:((i%89==3)?1e6f:u(rng));}
            vdl::Targets t;t.driveDb=kDriveMinDb+(kDriveMaxDb-kDriveMinDb)*(0.5f+0.5f*u(rng));t.outputDb=24*u(rng);
            t.mode=b%3;t.speed=(b/3)%3;t.eq=(b+1)%3;t.bypass=b%5==0;float* ch[]={l.data(),rr.data()};e->process(ch,2,size,t);
            for(int i=0;i<size;++i)if(!std::isfinite(l[i])||!std::isfinite(rr[i]))ok=false;}}
     check(ok,"Finite output: 4 rates x 5 block sizes x random automation + NaN/1e6 input",ok?1:0,"");}
    {Run r(48000,2,2,0,kDriveMaxDb);std::vector<float> x(48000*8,0.0f);for(size_t n=0;n<96000;++n)x[n]=(float)std::sin(2*PI*50*double(n)/48000);
     r.go(x);double s=0;for(size_t n=x.size()-48000;n<x.size();++n)s+=double(x[n])*x[n];
     check(std::sqrt(s/48000)<1e-6,"Silence after 2 s full-scale 50 Hz (Hi, DRIVE max): last-second RMS",std::sqrt(s/48000),"FS");}

    // 12) CPU: stereo 48 kHz, 10 s noise at -12 dBFS
    {auto e=std::make_unique<vdl::Engine>();e->prepare(48000);std::vector<float> l(480000),rr(480000);std::mt19937 rng(3);std::uniform_real_distribution<float> u(-0.25f,0.25f);
     for(size_t i=0;i<l.size();++i){l[i]=u(rng);rr[i]=u(rng);}vdl::Targets t;t.mode=1;t.speed=1;t.eq=0;
     const auto t0=std::chrono::steady_clock::now();
     for(size_t i=0;i<l.size();i+=512){float* ch[]={l.data()+i,rr.data()+i};e->process(ch,2,(int)std::min<size_t>(512,l.size()-i),t);}
     const double sec=std::chrono::duration<double>(std::chrono::steady_clock::now()-t0).count();
     info("CPU: stereo 48 kHz, wall time per second of audio (g++ -O2, this container)",sec/10,"s");}
    std::printf("RESULT %s (%d implementation check failures)\n",fails?"FAIL":"PASS",fails);
    return fails?1:0;
}
