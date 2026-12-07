#include "DspCore.h"
#include <cstdio>
#include <cstring>
#include <limits>
using namespace vdl_comp;
int main(){
 int bad=0;
#ifndef GMK_DK_BRIDGE
 // Analytic hard/soft knee gain law; these are demo math tests, not hardware gates.
 if(std::abs(CompModel::reduction(0,-18,4,0)-13.5)>1e-12)++bad;
 if(std::abs(CompModel::reduction(-18,-18,4,6)-.5625)>1e-12)++bad;
#endif
 for(double sr:{44100.,48000.,96000.,192000.}){
#ifndef GMK_DK_BRIDGE
  CompModel m;m.prepare(2*sr);ModelTargets t;m.setTargets(t);
  float x[2]{.5f,.01f},sc[2]{1,0},out[2]{};
  for(int i=0;i<int(2*sr*.01);++i)m.processFrame(x,sc,out,2);
  // Exactly the implemented one-pole detector: 1 - exp(-N/(Fs*tau)).
  if(std::abs(m.env-(1-std::exp(-int(2*sr*.01)/(.01*2*sr))))>1e-10)++bad;
  const double env=m.env;sc[0]=0;
  for(int i=0;i<int(2*sr*.1);++i)m.processFrame(x,sc,out,2);
  if(std::abs(m.env-env*std::exp(-int(2*sr*.1)/(.1*2*sr)))>1e-8)++bad;
  if(std::abs(out[0]/x[0]-out[1]/x[1])>1e-6)++bad;
#endif
  // Arbitrary block partition gives the same stream with unchanged controls.
  CompRuntime a,b;a.prepare(sr);b.prepare(sr);float l[8192],r[8192];
  for(int i=0;i<8192;++i)l[i]=r[i]=.7f*std::sin(.031f*i);
  Targets p;float* ca[]{l};a.process(ca,1,8192,p);
  for(int i=0;i<8192;){int n=std::min(1+(i%257),8192-i);float* cb[]{r+i};b.process(cb,1,n,p);i+=n;}
  if(std::memcmp(l,r,sizeof(l)))++bad;
#ifdef GMK_DK_BRIDGE
  // Metering is level-dependent gain loss: a small 1 kHz tone (1 mV, linear region) reads ~0 dB whatever the
  // circuit's own gain or loss; the output RMS ratio equals the linearised gain the meter uses as reference.
  CompModel bm; bm.prepare(2*sr); ModelTargets bt; bm.setTargets(bt);
  float bsc[2]{0,0}, bout[2]{};
  for(int i=0;i<int(2*sr*.5);++i){const float x=float(1e-3*std::sin(6.283185307179586*1000.*i/(2*sr)));float bx[2]{x,x};bm.processFrame(bx,bsc,bout,2);}
  if(!bm.restGainOk||!std::isfinite(bm.grDb())||bm.grDb()>.1){std::printf("bridge small-signal grDb=%g (restGainOk=%d)\n",bm.grDb(),int(bm.restGainOk));++bad;}
  bm.reset();
  if(bm.grDb()!=0.) ++bad;
#endif
#ifndef GMK_DK_BRIDGE
  // External mono sidechain drives linked gain reduction independently of quiet audio.
  CompRuntime external,internal;external.prepare(sr);internal.prepare(sr);
  float mainA[128],mainB[128],side[128];float* ia[]{mainA};float* ib[]{mainB};const float* is[]{side};
  for(int j=0;j<500;++j){for(int i=0;i<128;++i){mainA[i]=mainB[i]=.001f;side[i]=1;}
   external.process(ia,1,128,p,is,1);internal.process(ib,1,128,p);}
  if(!(external.model.grDb()>10&&internal.model.grDb()<.001))++bad;
#endif
  // Bypass keeps envelope/path state alive: re-entry matches an always-running wet state.
  CompRuntime continuous,by;continuous.prepare(sr);by.prepare(sr);
  float mainA2[128],mainB2[128];float* ia2[]{mainA2};float* ib2[]{mainB2};
  for(int j=0;j<200;++j){for(int i=0;i<128;++i)mainA2[i]=mainB2[i]=.6f*std::sin(.04f*(j*128+i));
   Targets tb=p;tb.bypass=j<100;continuous.process(ia2,1,128,p);by.process(ib2,1,128,tb);
   if(j>180&&std::memcmp(mainA2,mainB2,sizeof(mainA2)))++bad;
  }
  p.driveDb=NAN;p.outputDb=INFINITY;p.mix=NAN;p.model={NAN,INFINITY,NAN,-INFINITY,NAN};
  mainA2[0]=NAN;mainA2[1]=INFINITY;
  float side2[128]{};const float* is2[]{side2};
  CompRuntime safety;safety.prepare(sr);
  safety.process(ia2,1,128,p,is2,1);
  for(float v:mainA2)if(!std::isfinite(v))++bad;
  std::printf("rate=%.0f cumulative failures=%d\n",sr,bad);
 }
 std::printf("%s model law/ballistics/link, partition, external SC, bypass state, invalid inputs\n",bad?"FAIL":"PASS");return bad?1:0;
}
