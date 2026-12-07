#include "PluginProcessor.h"
const juce::String VdlProcessor::getName() const{return JucePlugin_Name;}
VdlProcessor::VdlProcessor():AudioProcessor(BusesProperties().withInput("Input",juce::AudioChannelSet::stereo(),true).withOutput("Output",juce::AudioChannelSet::stereo(),true)),state(*this,nullptr,"STATE",layout()){
    drive=state.getRawParameterValue("drive");output=state.getRawParameterValue("output");
    mode=state.getRawParameterValue("mode");bypass=state.getRawParameterValue("bypass");
}
juce::AudioProcessorValueTreeState::ParameterLayout VdlProcessor::layout(){
    juce::AudioProcessorValueTreeState::ParameterLayout p;
    p.add(std::make_unique<juce::AudioParameterFloat>("drive","Drive",juce::NormalisableRange<float>(-24,36,0.1f,0.6f),0,juce::AudioParameterFloatAttributes().withLabel("dB")));
    p.add(std::make_unique<juce::AudioParameterFloat>("output","Output",juce::NormalisableRange<float>(-48,24,0.1f),0,juce::AudioParameterFloatAttributes().withLabel("dB")));
    juce::StringArray names;for(auto name:vdl::kModeNames)names.add(name);
    p.add(std::make_unique<juce::AudioParameterChoice>("mode","Mode",names,0));
    p.add(std::make_unique<juce::AudioParameterBool>("bypass","Bypass",false));return p;
}
void VdlProcessor::prepareToPlay(double sr,int){engine.prepare(sr);setLatencySamples(vdl::kLatencySamples);}
bool VdlProcessor::isBusesLayoutSupported(const BusesLayout& l) const{
    const auto c=l.getMainInputChannelSet();return(c==juce::AudioChannelSet::mono()||c==juce::AudioChannelSet::stereo())&&c==l.getMainOutputChannelSet();
}
// RT_BEGIN: allocation/ownership/locks/I/O are forbidden in this entire call tree.
void VdlProcessor::processBlock(juce::AudioBuffer<float>& buffer,juce::MidiBuffer& midi){
    juce::ScopedNoDenormals denormals;
    (void)midi;
    for(int c=getTotalNumInputChannels();c<getTotalNumOutputChannels();++c)buffer.clear(c,0,buffer.getNumSamples());
    vdl::Targets t;t.driveDb=drive->load(std::memory_order_relaxed);t.outputDb=output->load(std::memory_order_relaxed);
    const float modeValue=mode->load(std::memory_order_relaxed);
    t.mode=std::isfinite(modeValue)?(int)std::clamp(modeValue,0.0f,(float)(vdl::kModes-1)):0;
    t.bypass=bypass->load(std::memory_order_relaxed)>0.5f;
    engine.process(buffer.getArrayOfWritePointers(),juce::jmin(2,getTotalNumInputChannels()),buffer.getNumSamples(),t);
}
// RT_END
void VdlProcessor::getStateInformation(juce::MemoryBlock& dest){auto xml=state.copyState().createXml();copyXmlToBinary(*xml,dest);}
void VdlProcessor::setStateInformation(const void* data,int n){auto xml=getXmlFromBinary(data,n);if(xml&&xml->hasTagName(state.state.getType()))state.replaceState(juce::ValueTree::fromXml(*xml));}
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter(){return new VdlProcessor();}
