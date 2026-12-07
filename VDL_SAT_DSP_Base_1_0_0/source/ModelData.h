// DIAGNOSTIC DEMO ONLY: bounded identity and half-gain curves, no hardware data.
#pragma once
namespace vdl {
inline constexpr int kFamily=0,kModes=2,kNodes=3,kOrder=1,kTaps=1;
inline constexpr double kFitRate=96000,kHpfHz=0;
inline constexpr const char* kModeNames[kModes]={"Demo unity clamp","Demo half clamp"};
inline constexpr double kX[kModes][kNodes]={{-1,0,1},{-1,0,1}};
inline constexpr double kY[kModes][kNodes]={{-1,0,1},{-.5,0,.5}};
inline constexpr double kInputScale[kModes]={1,1};
inline constexpr double kEnvelopeSeconds[kModes]={.05,.05};
inline constexpr double kCoefficients[kModes][2][kOrder][kTaps]={{{{1}},{{0}}},{{{.5}},{{0}}}};
}
