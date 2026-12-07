#pragma once
#include <JuceHeader.h>
#include "DspCore.h"
#if VDL_HAS_SKIN
 #include "NebulaSkin.h"
#endif
static_assert(std::atomic<float>::is_always_lock_free,"Audio parameters require lock-free float atomics on this platform");
class VdlProcessor final:public juce::AudioProcessor {
public:
    VdlProcessor();
    void prepareToPlay(double,int) override;
    void releaseResources() override {}
    void processBlock(juce::AudioBuffer<float>&,juce::MidiBuffer&) override;
    bool isBusesLayoutSupported(const BusesLayout&) const override;
    const juce::String getName() const override;
    bool acceptsMidi() const override{return false;}
    bool producesMidi() const override{return false;}
    double getTailLengthSeconds() const override{return 0;}
    bool hasEditor() const override{return true;}
    juce::AudioProcessorEditor* createEditor() override;
    int getNumPrograms() override{return 1;}
    int getCurrentProgram() override{return 0;}
    void setCurrentProgram(int) override{}
    const juce::String getProgramName(int) override{return {};}
    void changeProgramName(int,const juce::String&) override{}
    void getStateInformation(juce::MemoryBlock&) override;
    void setStateInformation(const void*,int) override;
    juce::AudioProcessorParameter* getBypassParameter() const override{return state.getParameter("bypass");}
    juce::AudioProcessorValueTreeState state;
#if VDL_HAS_SKIN
    nebulaskin::MeterSource meters;
#endif
private:
    static juce::AudioProcessorValueTreeState::ParameterLayout layout();
    vdl::Engine engine;
    std::atomic<float>* drive=nullptr,*speed=nullptr,*mode=nullptr,*eq=nullptr,*output=nullptr,*bypass=nullptr;
};
