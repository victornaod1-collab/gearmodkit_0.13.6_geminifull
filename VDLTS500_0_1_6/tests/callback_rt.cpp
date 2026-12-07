// Linked to the actual JUCE processor, including its APVTS and engine call tree.
#define VDL_RT_GUARD_ONLY
#include "rt_probe.cpp"
#include "PluginProcessor.h"
int main(){
    juce::ScopedJuceInitialiser_GUI init;
    for(double sr:{44100.,48000.,96000.,192000.}){
        VdlProcessor processor;processor.prepareToPlay(sr,8193);
        juce::AudioBuffer<float> buffer(2,8193);juce::MidiBuffer midi;
        for(int n:{0,1,17,64,257,8193})for(int b=0;b<16;++b){
            buffer.setSize(2,n,false,false,true);
            for(int c=0;c<2;++c)for(int i=0;i<n;++i)buffer.setSample(c,i,(float)(.8*std::sin(.013*(b*n+i))));
            for(const char* key:{"drive","speed","mode","eq","output","bypass"}){
                auto* p=processor.state.getParameter(key);p->setValueNotifyingHost(b%2?1.0f:0.0f);
            }
            armed=true;processor.processBlock(buffer,midi);armed=false;
            for(int c=0;c<2;++c)for(int i=0;i<n;++i)if(!std::isfinite(buffer.getSample(c,i)))return 3;
        }
        processor.releaseResources();
    }
    std::printf("JUCE processBlock: alloc=%lu free=%lu\n",allocations,frees);return allocations||frees?1:0;
}
