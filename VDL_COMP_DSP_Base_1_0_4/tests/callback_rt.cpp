#define VDL_RT_GUARD_ONLY
#include "rt_guard.h"
#include "PluginProcessor.h"
int main(){
 juce::ScopedJuceInitialiser_GUI init;
 for(double sr:{44100.,48000.,96000.,192000.}){
  CompProcessor p;p.prepareToPlay(sr,8193);vdl_comp::Engine reference;reference.prepare(sr);juce::MidiBuffer midi;juce::AudioBuffer<float> b(2,8193);
  for(int n:{0,1,17,64,257,8193})for(int pass=0;pass<8;++pass){
   b.setSize(2,n,false,false,true);b.clear();
   for(int i=0;i<n;++i){b.setSample(0,i,.7f*std::sin(.03f*i));b.setSample(1,i,.3f*std::sin(.07f*i));}
   p.state.getParameter("bypass")->setValueNotifyingHost(pass%2?1:0);
   juce::AudioBuffer<float> expected;expected.makeCopyOf(b);
   float controls[vdl_comp::kParamCount];for(int k=0;k<vdl_comp::kParamCount;++k)controls[k]=p.state.getRawParameterValue(vdl_comp::kId[k])->load();
   const bool bypass=p.state.getRawParameterValue("bypass")->load()>.5f;
   reference.process(expected.getArrayOfWritePointers(),2,n,controls,bypass);
   armed=true;p.processBlock(b,midi);armed=false;
   for(int c=0;c<2;++c)for(int i=0;i<n;++i)if(b.getSample(c,i)!=expected.getSample(c,i))return 4;
   for(int c=0;c<2;++c)for(int i=0;i<n;++i)if(!std::isfinite(b.getSample(c,i)))return 2;
  }
 }
 std::printf("JUCE callback alloc=%lu free=%lu (external SC bus not exercised here)\n",allocations,frees);return allocations||frees?1:0;
}
