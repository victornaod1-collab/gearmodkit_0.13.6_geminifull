#pragma once
#include "CompRuntime.h"
#include "Params.h"
namespace vdl_comp {
static_assert(kParamCount==8,"Update Block::targets when changing model controls");
static_assert(sameId(kId[0],"drive")&&sameId(kId[1],"output")&&sameId(kId[2],"mix")&&sameId(kId[3],"threshold")&&sameId(kId[4],"ratio")&&sameId(kId[5],"attack")&&sameId(kId[6],"release")&&sameId(kId[7],"knee"),"Update Block::targets mapping for the new controls");
struct Block {
 CompRuntime runtime; double rate=48000;
 void prepare(double sr,int) noexcept {rate=sr;runtime.prepare(sr);}
 void reset() noexcept {runtime.reset();}
 int latencySamples() const noexcept {return CompRuntime::kLatency;}
 static Targets targets(const float* p,bool bypass) noexcept {
  Targets t;t.driveDb=p[0];t.outputDb=p[1];t.mix=p[2];t.bypass=bypass;t.model={p[3],p[4],p[5],p[6],p[7]};return t;
 }
 void process(float* const* ch,int nc,int n,const float* p,bool bypass,const float* const* sc=nullptr,int scChannels=0) noexcept {runtime.process(ch,nc,n,targets(p,bypass),sc,scChannels);}
};
}
