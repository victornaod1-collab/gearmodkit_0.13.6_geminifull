// Fixed-storage candidates. Parameters/tables are generated OFF the audio thread.
#pragma once
#include <algorithm>
#include <cmath>
#include "ModelData.h"
#include "CubicAdaa.h"
namespace vdl {
struct Curve {
    double x[kNodes]{}, y[kNodes]{}, a[kNodes]{}, b[kNodes]{};
    void prepare(int m) noexcept {
        for(int i=0;i<kNodes;++i){ x[i]=kX[m][i]; y[i]=kY[m][i]; a[i]=b[i]=0; }
        for(int i=0;i<kNodes-1;++i){
            const double d=x[i+1]-x[i], s=(y[i+1]-y[i])/d;
            a[i+1]=a[i]+y[i]*d+s*d*d/2;
            b[i+1]=b[i]+a[i]*d+y[i]*d*d/2+s*d*d*d/6;
        }
    }
    int segment(double u) const noexcept {
        int lo=0,hi=kNodes-1;
        while(hi-lo>1){int m=(lo+hi)/2;if(u<x[m])hi=m;else lo=m;}
        return lo;
    }
    double f(double u) const noexcept {
        if(u<=x[0])return y[0];if(u>=x[kNodes-1])return y[kNodes-1];
        int i=segment(u);return y[i]+(u-x[i])*(y[i+1]-y[i])/(x[i+1]-x[i]);
    }
    double F1(double u) const noexcept {
        int i=u<x[0]?0:(u>=x[kNodes-1]?kNodes-1:segment(u));double d=u-x[i];
        double s=(i==kNodes-1||u<x[0])?0:(y[i+1]-y[i])/(x[i+1]-x[i]);
        return a[i]+y[i]*d+s*d*d/2;
    }
    double F2(double u) const noexcept {
        int i=u<x[0]?0:(u>=x[kNodes-1]?kNodes-1:segment(u));double d=u-x[i];
        double s=(i==kNodes-1||u<x[0])?0:(y[i+1]-y[i])/(x[i+1]-x[i]);
        return b[i]+a[i]*d+y[i]*d*d/2+s*d*d*d/6;
    }
};
}
#include "Adaa.h"
namespace vdl {
// Polynomial parallel FIR, optionally conditioned by a smoothed squared-input envelope.
// Taps represent physical delays at kFitRate. prepare() maps them into the 4x-rate ring.
// Linear fractional-tap interpolation is a declared approximation; validate each target rate.
struct RawBlock {
    Curve curve; Adaa2 adaa; Fir3 correction;
    vdl341::Curve cubic; vdl341::Adaa2 cubicAdaa; vdl341::Fir3 cubicCorrection;
    double cc[(kNodes-1)*4]{}, f1[kNodes]{}, f2[kNodes]{};
    void prepareCubic(int m) noexcept {
        const double h=kX[m][1]-kX[m][0];double slopes[kNodes]{};
        for(int i=1;i<kNodes-1;++i)slopes[i]=(kY[m][i+1]-kY[m][i-1])/(2*h);
        f1[0]=f2[0]=0;
        for(int i=0;i<kNodes-1;++i){
            double* c=cc+4*i;double delta=(kY[m][i+1]-kY[m][i])/h;
            c[0]=kY[m][i];c[1]=slopes[i];c[2]=(3*delta-2*slopes[i]-slopes[i+1])/h;c[3]=(slopes[i]+slopes[i+1]-2*delta)/(h*h);
            f1[i+1]=f1[i]+h*(c[0]+h*(c[1]/2+h*(c[2]/3+h*c[3]/4)));
            f2[i+1]=f2[i]+f1[i]*h+h*h*(c[0]/2+h*(c[1]/6+h*(c[2]/12+h*c[3]/20)));
        }
        cubic.init(cc,f1,f2,kNodes-1,kX[m][0],h);cubicAdaa={};cubicCorrection={};
    }
    static constexpr int kRing=1024;
    float history[2][5][kRing]{};
    int tapIndex[kTaps]{}, pos=0;
    float tapFraction[kTaps]{}, envelope=0, envA=1, z1=0,z2=0;
    int mode=0;
    void prepare(double rate,int m) noexcept {
        mode=m;curve.prepare(m);if constexpr(kFamily==3)prepareCubic(m);adaa=Adaa2{};correction=Fir3{};
        for(auto& bank:history)for(auto& h:bank)std::fill(h,h+kRing,0.0f);
        envelope=0;pos=0;z1=z2=0;
        envA=1.0f-std::exp(-1.0f/(float(rate)*kEnvelopeSeconds[m]));
        for(int i=0;i<kTaps;++i){double t=i*rate/kFitRate;tapIndex[i]=(int)t;tapFraction[i]=(float)(t-tapIndex[i]);}
    }
    float process(float u) noexcept {
        if constexpr(kFamily==3) return cubicCorrection.step((float)cubicAdaa.step(cubic,u));
        if constexpr(kFamily==0) return correction.step((float)adaa.step(curve,u));
        const float z=(float)std::clamp(u/kInputScale[mode],-1.0,1.0);
        envelope+=envA*(z*z-envelope);float power=z;
        for(int n=0;n<kOrder;++n){
            history[0][n][pos]=power;
            if constexpr(kFamily==2)history[1][n][pos]=power*envelope;
            power*=z;
        }
        double sum=0;
        for(int e=0;e<(kFamily==2?2:1);++e)for(int n=0;n<kOrder;++n)for(int t=0;t<kTaps;++t){
            const int p=(pos-tapIndex[t]+kRing)%kRing,q=(p+kRing-1)%kRing;
            const float v=history[e][n][p]+tapFraction[t]*(history[e][n][q]-history[e][n][p]);
            sum+=kCoefficients[mode][e][n][t]*v;
        }
        pos=(pos+1)%kRing;
        // Match the two 4x samples of ADAA2 + correction latency in the static path.
        const float y=z2;z2=z1;z1=(float)sum;return y;
    }
};
}
