// Diagnostic feedforward peak compressor. DESIGN DEMO ONLY, no hardware claim.
// This whole file is replaceable: detector, topology, gain law, timing, stereo link.
#pragma once
#include <algorithm>
#include <cmath>
namespace vdl_comp {
struct ModelTargets { float thresholdDb=-18, ratio=4, attackMs=10, releaseMs=100, kneeDb=6; };
inline float safe(float x,float lo,float hi,float fallback) noexcept {
    return std::isfinite(x)?std::clamp(x,lo,hi):fallback;
}
struct CompModel {
    // Additional audio latency, in oversampled (2x) samples. Must be even for integer host PDC.
    static constexpr int kLatencyOs=0;
    double rate=96000,env=0,a=0,r=0;ModelTargets t;
    void prepare(double osRate) noexcept {rate=osRate;env=0;setTargets({});}
    void reset() noexcept {env=0;}
    void setTargets(const ModelTargets& in) noexcept {
        t.thresholdDb=safe(in.thresholdDb,-60,0,-18);t.ratio=safe(in.ratio,1,20,4);
        t.attackMs=safe(in.attackMs,.1f,200,10);t.releaseMs=safe(in.releaseMs,5,3000,100);
        t.kneeDb=safe(in.kneeDb,0,24,6);
        a=std::exp(-1/(.001*t.attackMs*rate));r=std::exp(-1/(.001*t.releaseMs*rate));
    }
    static double reduction(double level,double threshold,double ratio,double knee) noexcept {
        const double x=level-threshold,s=1-1/ratio;
        if(knee<=0)return std::max(0.0,x)*s;
        if(x<=-knee*.5)return 0;
        if(x>=knee*.5)return x*s;
        const double z=x+knee*.5;return s*z*z/(2*knee);
    }
    double grDb() const noexcept {
        return reduction(20*std::log10(std::max(env,1e-15)),t.thresholdDb,t.ratio,t.kneeDb);
    }
    // sc is aligned to input. Internal SC = driven input; external SC = un-driven sidechain.
    // Model owns linking and all feedback/memory. No assumed detector state in runtime.
    void processFrame(const float* input,const float* sc,float* output,int channels) noexcept {
        double peak=0;for(int c=0;c<channels;++c)peak=std::max(peak,std::abs(double(sc[c])));
        const double coeff=peak>env?a:r;env=peak+coeff*(env-peak);
        if(env<1e-30)env=0;
        const double gain=std::exp(-.11512925464970229*grDb());
        for(int c=0;c<channels;++c)output[c]=float(input[c]*gain);
    }
};
}
