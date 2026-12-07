// netlist TS500 golden r2 sha256 1331c01e8b4029bad3d52cbeafb7da639a6cd26fdf9f9676c1537d834e1a7489
// TS500 device data. Component values: Sound Skulptor TS500 schematic Rev 1.4 sheets 1-3 + parts list
// (parts list states "Schematic Rev 1.5"; every value used here matched between the two documents).
// Labels: [V] verified from documents, [I] inferred, [U] unverified placeholder.
#pragma once
namespace vdl {
inline constexpr int kModes=3;   // SW1 "Tape" switch, base parameter ID "mode"
inline constexpr const char* kModeNames[kModes]={"Sat - (Lo)","Sat ~ (Mid)","Sat + (Hi)"};
namespace ts500 {
// Calibration (approved 2026-11-09): full-scale sine peak = +22 dBu RMS at the XLR input.
inline constexpr double kVoltsPerFS=13.790838;                       // 0.7745967 V * sqrt(2) * 10^(22/20)
// Input / DRIVE, sheet 1 [V]
inline constexpr double R1=6200,R2=3900,R60=10000;                    // T1 1:1 -> U1b
inline constexpr double R3=2200,R4=2200,P1=10000,R5=100000;           // U1a T-network, P1 10k LIN ("10K LINA")
inline constexpr float kDriveMinDb=-15.0678f,kDriveMaxDb=13.8789f;   // network end points (checked in product_test)
// U2a pre-emphasis [V]
inline constexpr double R7=1000,R8=5600,C4=10e-9,C5=220e-12;
// SW1 saturation selector, D1/D2 Z2V4 back-to-back, D3 1N914 [V]
inline constexpr double R9=10000,R10=10000,R11=100000,C6=470e-9;
// U3b [V]
inline constexpr double R12=3300,R13=10000,C7=10e-6;
// U2b playback amplifier R19 -> R20 || 4 x (R + C) [V]
inline constexpr double R19=3300,R20=180000;
inline constexpr double R21=22000,R22=15000,R23=10000,R24=8200,C19=22e-9,C20=10e-9,C21=4.7e-9,C22=2.2e-9;
inline constexpr double kPbR[4]={R21,R22,R23,R24},kPbC[4]={C19,C20,C21,C22};
// U10a head bump: network 1 (cut, + input) and 2 (boost, - input), gyrators 470k / 1k2 [V]
// speed index 0 = 7.5", 1 = 15", 2 = 30";  HB1 = 15" + 7.5", HB2 = 7.5"
inline constexpr double R25=10000,R26=10000,R29=10000,R32=10000,R27=470000,R28=1200;
// speed caps are netlist parts summed per DG412 state: HB1 adds C24/C27 (cut) and C30/C33 (boost), HB2 adds C25/C28 and C31/C34
inline constexpr double C23=68e-9,C24=33e-9,C25=47e-9,C26=15e-9,C27=6.8e-9,C28=10e-9;
inline constexpr double C29=150e-9,C30=68e-9,C31=100e-9,C32=33e-9,C33=15e-9,C34=22e-9;
inline constexpr double kCutCs[3]={C23+C24+C25,C23+C24,C23},kCutCp[3]={C26+C27+C28,C26+C27,C26};
inline constexpr double kBoostCs[3]={C29+C30+C31,C29+C30,C29},kBoostCp[3]={C32+C33+C34,C32+C33,C32};
// U10b Sallen-Key low-pass; C2 = none / LP1 (C36) / LP1+LP2 (C36+C37) [V]
inline constexpr double R33=3300,C35=1e-9,C38=4.7e-9;
inline constexpr double C36=2.2e-9,C37=2.2e-9;
inline constexpr double kLpC2[3]={0.0,C36,C36+C37};
// U11a de-emphasis [V]
inline constexpr double R35=5600,R36=5600,R37=1000,C39=10e-9,C40=220e-12;
// U12a x2 + T2 1:2 [V ratio; transformer modelled ideal: no spec published]
inline constexpr double kOutStageGain=4.0;
// Class-A output stage, sheet 3 [V schematic, I load]: Q1 2N6488 emitter follower, U13 LM1086 current sink
// Iq = 1.25 V / R42 39R = 32 mA. TP7 sees T2 primary: 5.2 ohm + (23 ohm + R43 1k || RL)/4 (DCR: JPK, forum topic 304).
// Q1 cut-off when TP7 < -Iq * Rload -> hard negative clip; positive: U12a swing 14.5 V - Vbe - R41 drop ~ 13.5 V [I].
// RL = 10k (typical balanced input) [U]. P2 (OUTPUT, 10kB) sits before U12a: plugin output <= 0 dB acts as P2.
inline constexpr double R42=39,R43=1000,kT2PriDcr=5.2,kT2SecDcr=23.0,kLoadAssumed=10000;
inline constexpr double kClassAIq=1.25/R42;
inline constexpr double kClassANegV=kClassAIq*(kT2PriDcr+(kT2SecDcr+R43*kLoadAssumed/(R43+kLoadAssumed))/4.0);
inline constexpr double kClassAPosV=13.5;
// OPA2134 swing, linear to 0.9 x V then tanh to V.
// Buffers U3a/U4/U5 (5 x 620R into HD1) = TP2 = U3b out: setup guide step 5, TP2 6.5 VAC = 3 dB below clip -> 13.0 V [V anchor].
// Lightly loaded stages U1b, U1a, U2a, U10a (2-10k): TI OPA2134 datasheet, Vs +-15 V, RL 2k: (V+)-1.5 / (V-)+1.2 V;
// on the +-16 V rails (setup guide step 3): +14.5 / -14.8 V -> symmetric 14.5 V [I].
inline constexpr double kRailBufV=13.0,kRailOpV=14.5,kRailKnee=0.9;
// Diode models [I]: 1N914 SPICE-class; Z2V4 typical curve 1.5 V @ 0.1 mA, 2.0 V @ 1 mA, 2.4 V @ 5 mA
inline constexpr double kVt=0.025852;
inline constexpr double kD914Is=2.52e-9,kD914N=1.752,kD914Rs=0.568;
inline constexpr double kZfIs=4e-12,kZfN=1.1,kZrI0=1.0e-7,kZrVn=0.2172,kZRs=10.0;
// T1 = OEP Z3002 family [I: line input 1:1 10k:10k mu-metal can on the board photo; same part named in Sound Skulptor
// MU524 parts list (Z3002C); JPK on GroupDIY: input primary DCR "2.2k" from XLR]. Z3002E datasheet [V]: DCR 2k1 / 2k2,
// 61.2 H @ 100 Hz 0.27 V, 20 Hz-20 kHz +-0.2 dB, THD 1% max @ +20 dB. DCR divider into R1+R2 = -3.1 dB: explains
// JPK TP1 = 3.5 x input at DRIVE 10 (network max 4.94 x 0.70 = 3.46).
// Core: i_m = phi/L + a phi^3, a fitted to 1% THD @ +20 dBu, 20 Hz [I: low end of spec range], 10k source/load.
inline constexpr double kT1PriDcr=2100,kT1SecDcr=2200,kT1L=61.2,kT1Cubic=0.75186,kSourceOhms=50.0;   // source [U]
inline constexpr double kInputDcHz=1.0;   // unused since 0.1.6 (T1 magnetising inductance gives the LF corner)
// HD1 "simulation coil" = small EI iron-core inductor (assembly guide picture; designer: "actual iron core inductor ...
// inductive reactance and core saturation"). Evidence: Sound Skulptor forum (JPK reference unit + 4 builders), see
// tests/bench_jpk.cpp and Project doc claude/TS500_HW_EVIDENCE_FORUM.md.
// Circuit layer (HD1 linear, pending HD1 value in netlist):
//   kHeadC [FIT on JPK TP3/TP2 1 kHz]: coil divider rho = c Zf_inf Y(s) -> Rdc ~1.1 ohm, 7.4 mH @100 Hz, 3.6 mH @1 kHz.
// Target-fit layer (UNVERIFIED, switch kHd1CoreFit / RawBlock::coreFit):
//   kCoreSatH [FIT 0.1.4: least squares on Christoph tilt + 5-unit SAT Mid/Lo, Hi/Lo]: tanh saturation of the core.
//   Data constrain Hs >= ~1.4 only (cost flat above 1.7): HD1 is near-linear in TP2 2-6 VAC; above that extrapolated.
//   0.1.3 value 1.11 rejected (cost 0.21 vs 0.126). Rayleigh off: wrong sign vs data (eta <= ~0.10).
inline constexpr double kCoreRayleigh=0.0;
inline constexpr double kHeadC=0.5099;
inline constexpr double kCoreSatH=2.725;
inline constexpr bool kHd1CoreFit=true;
inline constexpr int kCoreBins=16;
inline constexpr double kCoreRangeLo=0.008,kCoreRangeHi=1.25;
}}
