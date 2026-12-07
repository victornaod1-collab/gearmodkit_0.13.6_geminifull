#include "PluginProcessor.h"
static juce::AudioProcessorValueTreeState::ParameterLayout layout(){
 juce::AudioProcessorValueTreeState::ParameterLayout p;
 for(int i=0;i<vdl_comp::kParamCount;++i)p.add(std::make_unique<juce::AudioParameterFloat>(juce::ParameterID{vdl_comp::kId[i],1},vdl_comp::kName[i],juce::NormalisableRange<float>(vdl_comp::kMin[i],vdl_comp::kMax[i],vdl_comp::kStep[i]),vdl_comp::kDefault[i]));
 p.add(std::make_unique<juce::AudioParameterBool>(juce::ParameterID{"bypass",1},"Bypass",false));return p;
}
CompProcessor::CompProcessor():AudioProcessor(BusesProperties().withInput("Input",juce::AudioChannelSet::stereo(),true).withOutput("Output",juce::AudioChannelSet::stereo(),true).withInput("Sidechain",juce::AudioChannelSet::stereo(),false)),state(*this,nullptr,"STATE",layout()){
 for(int i=0;i<vdl_comp::kParamCount;++i)param[i]=state.getRawParameterValue(vdl_comp::kId[i]);
 bypass=state.getRawParameterValue("bypass");
}
bool CompProcessor::isBusesLayoutSupported(const BusesLayout& l) const{
 const auto m=l.getMainInputChannelSet();if(m!=l.getMainOutputChannelSet()||(m!=juce::AudioChannelSet::mono()&&m!=juce::AudioChannelSet::stereo()))return false;
 if(l.inputBuses.size()!=2||l.outputBuses.size()!=1)return false;
 const auto s=l.getChannelSet(true,1);return s.isDisabled()||s==juce::AudioChannelSet::mono()||s==juce::AudioChannelSet::stereo();
}
// RT_BEGIN
void CompProcessor::processBlock(juce::AudioBuffer<float>& b,juce::MidiBuffer&){
 juce::ScopedNoDenormals guard;
 float values[vdl_comp::kParamCount];
 for(int i=0;i<vdl_comp::kParamCount;++i)values[i]=param[i]->load(std::memory_order_relaxed);
 const bool bypassOn=bypass->load(std::memory_order_relaxed)>.5f;
 const int count=getChannelCountOfBus(true,1);
 const float* const* sc=count?b.getArrayOfReadPointers()+getChannelIndexInProcessBlockBuffer(true,1,0):nullptr;
 engine.process(b.getArrayOfWritePointers(),getMainBusNumInputChannels(),b.getNumSamples(),values,bypassOn,sc,count);
}
// RT_END
void CompProcessor::getStateInformation(juce::MemoryBlock& dest){auto x=state.copyState().createXml();copyXmlToBinary(*x,dest);}
void CompProcessor::setStateInformation(const void* d,int n){auto x=getXmlFromBinary(d,n);if(x&&x->hasTagName("STATE"))state.replaceState(juce::ValueTree::fromXml(*x));}
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter(){return new CompProcessor();}
