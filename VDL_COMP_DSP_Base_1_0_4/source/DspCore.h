#pragma once
#include "Params.h"
#include "Block.h"
#include <algorithm>
#include <cmath>
namespace vdl_comp {
// Device-neutral host contract. Block owns oversampling, smoothing and bypass.
struct Engine {
    Block block;
    double rate=48000;
    int capacity=8193;
    void prepare(double sr,int maxBlock=8193) {
        rate=sr;capacity=maxBlock;block.prepare(sr,maxBlock);
    }
    void reset() noexcept {block.reset();}
    int latencySamples() const noexcept {return block.latencySamples();}
    void process(float* const* ch,int nch,int n,const float* params,bool bypass,const float* const* sc=nullptr,int scChannels=0) noexcept {
        if(n<=0||nch<=0)return;
        nch=std::min(nch,2);
        float p[kParamCount];
        for(int i=0;i<kParamCount;++i)p[i]=std::isfinite(params[i])?
            std::clamp(params[i],kMin[i],kMax[i]):kDefault[i];
        block.process(ch,nch,n,p,bypass,sc,scChannels);
    }
};
}
