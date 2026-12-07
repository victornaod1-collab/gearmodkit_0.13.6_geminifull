#include "PluginProcessor.h"
#if VDL_HAS_SKIN
 #include "VdlSkinData.h"
#endif
const juce::String VdlProcessor::getName() const{return JucePlugin_Name;}
VdlProcessor::VdlProcessor():AudioProcessor(BusesProperties().withInput("Input",juce::AudioChannelSet::stereo(),true).withOutput("Output",juce::AudioChannelSet::stereo(),true)),state(*this,nullptr,"STATE",layout()){
    drive=state.getRawParameterValue("drive");speed=state.getRawParameterValue("speed");mode=state.getRawParameterValue("mode");
    eq=state.getRawParameterValue("eq");output=state.getRawParameterValue("output");bypass=state.getRawParameterValue("bypass");
}
juce::AudioProcessorValueTreeState::ParameterLayout VdlProcessor::layout(){
    juce::AudioProcessorValueTreeState::ParameterLayout p;
    // DRIVE: host-normalised value = knob rotation (P1 linear), stored value = U1a stage gain in dB (network law)
    juce::NormalisableRange<float> driveRange(vdl::ts500::kDriveMinDb,vdl::ts500::kDriveMaxDb,
        [](float,float,float n){return (float)vdl::ts500::driveDbFromPosition(n);},
        [](float,float,float v){return (float)vdl::ts500::drivePositionFromDb(v);},
        [](float s,float e,float v){return juce::jlimit(s,e,v);});
    p.add(std::make_unique<juce::AudioParameterFloat>("drive","Drive",driveRange,(float)vdl::ts500::driveDbFromPosition(0.5),
        juce::AudioParameterFloatAttributes().withLabel("dB")));
    p.add(std::make_unique<juce::AudioParameterChoice>("speed","Speed",juce::StringArray{"7.5 ips","15 ips","30 ips"},1));
    juce::StringArray names;for(auto name:vdl::kModeNames)names.add(name);
    p.add(std::make_unique<juce::AudioParameterChoice>("mode","Tape",names,1));
    p.add(std::make_unique<juce::AudioParameterChoice>("eq","Bias/EQ",juce::StringArray{"EQ - (none)","EQ ~ (bump)","EQ + (full)"},1));
    p.add(std::make_unique<juce::AudioParameterFloat>("output","Output",juce::NormalisableRange<float>(-48,24,0.1f),0,juce::AudioParameterFloatAttributes().withLabel("dB")));
    p.add(std::make_unique<juce::AudioParameterBool>("bypass","Bypass",false));return p;
}
void VdlProcessor::prepareToPlay(double sr,int){engine.prepare(sr);setLatencySamples(vdl::kLatencySamples);}
bool VdlProcessor::isBusesLayoutSupported(const BusesLayout& l) const{
    const auto c=l.getMainInputChannelSet();return(c==juce::AudioChannelSet::mono()||c==juce::AudioChannelSet::stereo())&&c==l.getMainOutputChannelSet();
}
// RT_BEGIN: allocation/ownership/locks/I/O are forbidden in this entire call tree.
static int choiceIndex(const std::atomic<float>* p,int count) noexcept {
    const float v=p->load(std::memory_order_relaxed);return std::isfinite(v)?(int)std::clamp(v+0.5f,0.0f,(float)(count-1)):0;
}
void VdlProcessor::processBlock(juce::AudioBuffer<float>& buffer,juce::MidiBuffer& midi){
    juce::ScopedNoDenormals denormals;
    (void)midi;
    for(int c=getTotalNumInputChannels();c<getTotalNumOutputChannels();++c)buffer.clear(c,0,buffer.getNumSamples());
#if VDL_HAS_SKIN
    meters.pushIn(buffer);                 // before DSP
#endif
    vdl::Targets t;t.driveDb=drive->load(std::memory_order_relaxed);t.outputDb=output->load(std::memory_order_relaxed);
    t.mode=choiceIndex(mode,vdl::kModes);t.speed=choiceIndex(speed,3);t.eq=choiceIndex(eq,3);
    t.bypass=bypass->load(std::memory_order_relaxed)>0.5f;
    engine.process(buffer.getArrayOfWritePointers(),juce::jmin(2,getTotalNumInputChannels()),buffer.getNumSamples(),t);
#if VDL_HAS_SKIN
    meters.pushOut(buffer);                // after DSP; no pushGr (no compressor in this block)
#endif
}
// RT_END
juce::AudioProcessorEditor* VdlProcessor::createEditor(){
#if VDL_HAS_SKIN
    return nebulaskin::createSkinEditor(*this,state,meters,VdlSkinData::vdl_skin_zip,(size_t)VdlSkinData::vdl_skin_zipSize);
#else
    return new juce::GenericAudioProcessorEditor(*this);
#endif
}
void VdlProcessor::getStateInformation(juce::MemoryBlock& dest){auto xml=state.copyState().createXml();copyXmlToBinary(*xml,dest);}
void VdlProcessor::setStateInformation(const void* data,int n){auto xml=getXmlFromBinary(data,n);if(xml&&xml->hasTagName(state.state.getType()))state.replaceState(juce::ValueTree::fromXml(*xml));}
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter(){return new VdlProcessor();}
