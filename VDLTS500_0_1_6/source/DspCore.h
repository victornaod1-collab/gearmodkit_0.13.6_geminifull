// 0.1.4 base change (design requirement): output <= 0 dB is the TS500 OUTPUT pot P2, which sits before the class-A stage;
// output > 0 dB stays a digital gain after the model.
// GUI-free runtime. No heap access, locks, logging, I/O or ownership changes in process().
// TS500 0.1.0 base change (design requirement): the base ran one RawBlock per mode; the TS500 modes differ only in the
// SW1 clamp, so each channel runs ONE chain and the mode fade weights the three clamp branches inside it.
// Speed / BIAS-EQ switch the head-bump and low-pass sections with the same smoothstep fades. Transport/PDC unchanged.
#pragma once
#include "Transport.h"
#include "RawBlocks.h"
#include "Compensation.h"
namespace vdl {
// speed 0 = 7.5", 1 = 15", 2 = 30";  eq 0 = EQ- (no correction), 1 = EQ~ (head bump only), 2 = EQ+ (full correction)
struct Targets { float driveDb=0, outputDb=0; int mode=0, speed=1, eq=1; bool bypass=false, measurement=false; };
inline float referenceGain(int m,float drive) noexcept {
    const float p=(std::clamp(drive,kDriveMin,kDriveMax)-kDriveMin)*4;
    const int i=std::min((int)p,239);const float f=p-i;
    return dbToGain(kReferenceGainDb[m][i]+f*(kReferenceGainDb[m][i+1]-kReferenceGainDb[m][i]));
}
// Sheet 3 logic: HBE = not EQ+, STD = EQ-, HB1 = 15"+7.5", HB2 = 7.5", LP1 = STD.HB1, LP2 = STD.HB2
inline int bumpVariant(int speed,int eq) noexcept {return eq==2?0:1+speed;}
inline int lpVariant(int speed,int eq) noexcept {return eq!=0?0:(speed==0?2:(speed==1?1:0));}
struct Voice {
    Up2<2*kAM+2,kAM> upA{kAE};Up2<2*kBM+2,kBM> upB{kBE};
    Down2<2*kBM+2,kBM> dnB{kBE};Down2<2*kAM+2,kAM> dnA{kAE};
    RawBlock raw;float dry[128]{};int dp=0;
    void prepare(double sr,const ClampBank& bank) noexcept {
        upA.reset();upB.reset();dnA.reset();dnB.reset();raw.prepare(4*sr,bank);dp=0;std::fill(dry,dry+128,0.0f);
    }
    float process(float x,float drive,const float* mw,const float* bw,const float* lw,float p2=1.0f) noexcept {
        float a,b,s[4];upA.process(x,a,b);upB.process(a,s[0],s[1]);upB.process(b,s[2],s[3]);
        for(float& v:s)v=raw.process(v,drive,mw,bw,lw,p2);
        const float b0=dnB.process(s[0],s[1]),b1=dnB.process(s[2],s[3]);
        return dnA.process(b0,b1);
    }
    float delayDry(float x) noexcept {dry[dp]=x;const float y=dry[(dp-kLatencySamples+128)&127];dp=(dp+1)&127;return y;}
};
struct Engine {
    ClampBank bank;bool bankReady=false;
    Voice voices[2];Smooth1 drive,out;Fade modes[kModes],bumps[4],lps[3],bypass;bool first=true;
    Engine()=default;
    void prepare(double sr) noexcept {
        if(!bankReady){bank.build();bankReady=true;}          // rate independent: built once per engine
        for(auto& v:voices)v.prepare(sr,bank);
        drive.setTime(kDriveSmoothMs,sr);out.setTime(kDriveSmoothMs,sr);
        for(auto& m:modes)m.setTime(kModeFadeMs,sr);
        for(auto& f:bumps)f.setTime(kModeFadeMs,sr);
        for(auto& f:lps)f.setTime(kModeFadeMs,sr);
        bypass.setTime(kBypassFadeMs,sr);first=true;
    }
    void reset(double sr) noexcept {prepare(sr);}
    void process(float* const* ch,int channels,int n,const Targets& t) noexcept {
        channels=std::clamp(channels,0,2);if(n<=0||channels==0)return;
        const float d=std::isfinite(t.driveDb)?std::clamp(t.driveDb,ts500::kDriveMinDb,ts500::kDriveMaxDb):0;
        const float o=std::isfinite(t.outputDb)?std::clamp(t.outputDb,-48.0f,24.0f):0;
        const int mode=std::clamp(t.mode,0,kModes-1),speed=std::clamp(t.speed,0,2),eq=std::clamp(t.eq,0,2);
        const int bv=bumpVariant(speed,eq),lv=lpVariant(speed,eq);
        if(first){drive.snap(d);out.snap(o);
            for(int m=0;m<kModes;++m)modes[m].pos=m==mode?1:0;
            for(int k=0;k<4;++k)bumps[k].pos=k==bv?1:0;
            for(int k=0;k<3;++k)lps[k].pos=k==lv?1:0;
            bypass.pos=t.bypass?1:0;first=false;}
        auto driveProbe=drive,outProbe=out;driveProbe.next(d);outProbe.next(o);
        const bool driveSettled=driveProbe.y==drive.y&&driveProbe.z==drive.z,outSettled=outProbe.y==out.y&&outProbe.z==out.z;
        const float blockG=driveSettled?dbToGain(drive.y):0.0f,blockOg=outSettled?dbToGain(out.y):0.0f;
        float blockGain[kModes]{};
        if(driveSettled)for(int m=0;m<kModes;++m)blockGain[m]=t.measurement?1.0f:referenceGain(m,drive.y);
        for(int i=0;i<n;++i){
            const float dd=driveSettled?drive.y:drive.next(d),g=driveSettled?blockG:dbToGain(dd);
            const float og=outSettled?blockOg:dbToGain(out.next(o)),bp=bypass.next(t.bypass?1.0f:0.0f);
            float w[kModes],bw[4],lw[3],total=0,bt=0,lt=0,comp=0;
            for(int m=0;m<kModes;++m){w[m]=modes[m].next(m==mode?1.0f:0.0f);total+=w[m];}
            for(int k=0;k<4;++k){bw[k]=bumps[k].next(k==bv?1.0f:0.0f);bt+=bw[k];}
            for(int k=0;k<3;++k){lw[k]=lps[k].next(k==lv?1.0f:0.0f);lt+=lw[k];}
            for(auto& v:w)v/=std::max(total,1e-20f);
            for(auto& v:bw)v/=std::max(bt,1e-20f);
            for(auto& v:lw)v/=std::max(lt,1e-20f);
            for(int m=0;m<kModes;++m)comp+=w[m]*(driveSettled?blockGain[m]:(t.measurement?1:referenceGain(m,dd)));
            for(int c=0;c<channels;++c){float x=ch[c][i];if(!std::isfinite(x)||std::abs(x)>kInputLimit)x=0;
                const float wet=voices[c].process(x,g,w,bw,lw,std::min(og,1.0f))*comp*std::max(og,1.0f),dry=voices[c].delayDry(x);ch[c][i]=wet+bp*(dry-wet);}
        }
    }
private:
    Engine(const Engine&);Engine& operator=(const Engine&);   // non-copyable: voices point into this engine's ClampBank
};
}
