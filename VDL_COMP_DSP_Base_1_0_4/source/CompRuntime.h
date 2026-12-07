#pragma once
#include "Transport.h"
#include "CompModel.h"
namespace vdl_comp {
struct Targets {float driveDb=0,outputDb=0,mix=1;bool bypass=false;ModelTargets model;};
// Runtime independent of detector topology; FrameModel owns the complete compressor sound/state.
template<class FrameModel> struct Runtime {
    static_assert(FrameModel::kLatencyOs>=0 && FrameModel::kLatencyOs%2==0,"Model latency must be nonnegative/even at 2x; fractional host PDC requires a reviewed runtime change");
    static constexpr int kLatency=2*vdl::kAM+1+FrameModel::kLatencyOs/2;
    static_assert(kLatency<4096,"Delay exceeds fixed runtime capacity");
    struct Path {
        vdl::Up2<2*vdl::kAM+2,vdl::kAM> up{vdl::kAE},scUp{vdl::kAE};
        vdl::Down2<2*vdl::kAM+2,vdl::kAM> down{vdl::kAE};
        float dry[4096]{};
        void reset() noexcept {up.reset();scUp.reset();down.reset();std::fill(dry,dry+4096,0.f);}
    } paths[2];
    FrameModel model;vdl::Smooth1 drive,out,mix;vdl::Fade bypass;int pos=0;bool first=true;
    void prepare(double sr) noexcept {
        if(!std::isfinite(sr)||sr<8000||sr>384000)sr=48000;
        for(auto& p:paths)p.reset();model.prepare(2*sr);pos=0;first=true;
        drive.setTime(vdl::kDriveSmoothMs,sr);out.setTime(vdl::kDriveSmoothMs,sr);mix.setTime(vdl::kDriveSmoothMs,sr);
        bypass.setTime(vdl::kBypassFadeMs,sr);
    }
    void reset() noexcept {
        for(auto& p:paths)p.reset();model.reset();pos=0;first=true;
    }
    static float input(float x) noexcept {return std::isfinite(x)&&std::abs(x)<=vdl::kInputLimit?x:0;}
    void process(float* const* io,int nch,int n,const Targets& t,const float* const* sc=nullptr,int scChannels=0) noexcept {
        nch=std::clamp(nch,0,2);if(n<=0||nch==0)return;
        scChannels=sc?std::clamp(scChannels,0,2):0;
        const float d=safe(t.driveDb,-24,24,0),o=safe(t.outputDb,-48,24,0),mt=safe(t.mix,0,1,1);
        model.setTargets(t.model);
        if(first){drive.snap(d);out.snap(o);mix.snap(mt);bypass.pos=t.bypass?1:0;first=false;}
        for(int i=0;i<n;++i){
            const float gain=vdl::dbToGain(drive.next(d)),og=vdl::dbToGain(out.next(o));
            const float mx=mix.next(mt),bp=bypass.next(t.bypass?1.f:0.f);
            float up[2][2]{},side[2][2]{},dry[2]{},wet[2][2]{};
            for(int c=0;c<nch;++c){auto& p=paths[c];const float x=input(io[c][i]);
                p.dry[pos]=x;dry[c]=p.dry[(pos-kLatency+4096)&4095];
                p.up.process(x*gain,up[0][c],up[1][c]);
                // SC filter always advances, including while external bus is disconnected.
                const float sx=scChannels?input(sc[std::min(c,scChannels-1)][i]):0;
                p.scUp.process(sx,side[0][c],side[1][c]);
            }
            for(int k=0;k<2;++k)model.processFrame(up[k],scChannels?side[k]:up[k],wet[k],nch);
            for(int c=0;c<nch;++c){const float w=paths[c].down.process(wet[0][c],wet[1][c])*og;
                const float mixed=dry[c]+mx*(w-dry[c]);io[c][i]=bp>=1?dry[c]:mixed+bp*(dry[c]-mixed);}
            pos=(pos+1)&4095;
        }
    }
};
using CompRuntime=Runtime<CompModel>;
}
