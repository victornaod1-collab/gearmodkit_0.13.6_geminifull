// VDL542T device data = TS500 donor after the HW mods R2 (TRIM V2 + SAT V4 + BLEND V2 + HEADBUMP V1; hw_out/netlist/TS500.net
// + hw_out/BOM.csv, 2026-11-16), i.e. the circuit that will be soldered. Labels: [N] netlist/BOM value, [S] same assumption as the
// HW SPICE fixture (hw_out/spice), [I] inferred (documented), [U] unverified, [T] target-fit layer (UNVERIFIED).
#pragma once
namespace vdl { namespace k542 {
// Calibration (approved for VDLTS500 2026-11-09, kept): full-scale sine peak = +22 dBu RMS at the XLR input.
inline constexpr double kVoltsPerFS=13.790838;
// Input: T1 1:1 [S ideal] -> R1 -> R2 -> U1b virtual earth. U1b feedback R60 4k22 (TRIM V2): x R60/R2 = +0.69 dB cancels the
// U1a centre loss, so DRIVE_OUT at TRIM centre = donor BYPASS level (+0.02 dB) and TRIM spans -12.3 .. +12.4 dB [N].
// DRIVE_OUT (after TRIM) is the Blend dry tap and the TAPE OUT feed, as on the 542 (TRIM before the split).
inline constexpr double R1=6200,R2=3900,R60=4220,P3=20000,R38=47000;
// U12b SATURATION pre-gain (SAT V4), non-inverting, after the split and before the clamp: G = (R65 + R66 + P3A) / R65 [N]
inline constexpr double R65=3900,R66=4320;
// U1a TRIM: R3/R4 3k0 (TRIM V1), P1 10k lin, R5 100k [N]
inline constexpr double R3=3000,R4=3000,P1=10000,R5=100000;
// U2a pre-emphasis [N]
inline constexpr double R7=1000,R8=5600,C4=10e-9,C5=220e-12;
// SW1 HI clamp: R9 -> D1/D2 Z2V4 back to back (D3 shorted by SW1b HI) -> R10 -> C6 -> R11 [N]; diode curve = ClampTable.h [S]
inline constexpr double R9=10000,R10=10000,R11=100000,C6=470e-9;
// U3b record amplifier [N]
inline constexpr double R12=3300,R13=10000,C7=10e-6;
// Head drive: U3a/U4/U5 followers through 5 x 620R -> HD1 [N]. HD1 = HW placeholder HD1-P1 [S, I: not measured]: the linear
// coil whose impedance the donor replay EQ implies, Y = (Zf/c - 1)/Rs, at the manufacturer's published level TP3/TP2 =
// 2.7/6.0 VAC @ 1 kHz (donor R19 3k3) -> c = 1492.3 ohm (hw_out/spice/hd1_placeholder.py, models.inc: core-loss 127R ||
// 4 R-L branches, DCR 1.04 ohm, 7.3 mH LF -> 3.3 mH @ 1 kHz). With it U2b output = -(c / Rg) VU2, flat (SPICE +-0.05 dB,
// 30 Hz-20 kHz). The core's magnetising-current share 1 - Zf(inf)/Zf(s) does not depend on c.
inline constexpr double kHeadRs=620.0/5.0,kHd1C=1492.3;
// C8 replay coupling [N]: corner with Rg <= 0.2 Hz and < 0.05 dB head-node loading, not run in the engine (product_test reference only).
inline constexpr double C8=100e-6;
// U2b replay: R19 + P3B (SATURATION gang B) into R20 || 4 x (R + C) [N]
inline constexpr double R19=8250,R20=180000;
inline constexpr double kPbR[4]={22000,15000,10000,8200},kPbC[4]={22e-9,10e-9,4.7e-9,2.2e-9};
// U10a head bump, SW3 LO (bump + LP on). Index 0 = 15 ips (DG412 HB1 on: C24, C27, C30, C33 added), 1 = 30 ips [N]
// R26 18k / C30 180n / C32 12n = HEADBUMP V1. U6 DG412 Ron in series with R26 and R29 [S, fixture 25 ohm].
inline constexpr double kRon=25,R25=10000,R26=18000,R29=10000,R32=10000,R27=470000,R28=1200;
inline constexpr double kCutCs[2]={68e-9+33e-9,68e-9},kCutCp[2]={15e-9+6.8e-9,15e-9};
inline constexpr double kBoostCs[2]={150e-9+180e-9,150e-9},kBoostCp[2]={12e-9+15e-9,12e-9};
// U10b Sallen-Key: 15 ips LP1 = C36 1n (HEADBUMP V1), 30 ips none [N]
inline constexpr double R33=3300,C35=1e-9,C38=4.7e-9;
inline constexpr double kLpC2[2]={1e-9,0.0};
// U11a de-emphasis, input R35 5k6 + RV1 10k trimmer at its nominal 1k5 = 7k1 (BLEND V2: wet = dry with HD1-P1) [N]
inline constexpr double R35=7100,R36=5600,R37=1000,C39=10e-9,C40=220e-12;
// BLEND: wet DEEMP_OUT -> C41 -> P2 HI; dry DRIVE_OUT -> P2 LO; wiper D -> SW2b -> TP6, R38 load. P2 10k lin [N]
inline constexpr double C41=10e-6,P2=10000;
// U12a output amp (gain 1 + R40/R39) + SILK in its NFB; T2 1:2 [S ideal]. C54/C64 47p omitted (< 0.001 dB to 20 kHz).
inline constexpr double R39=5600,R40=5600,kT2=2.0;
// SILK [T] (0.3.0, DSP-only, user decision 2026-11-15: Silk is emulated, not built -> no HW constraint). Max-Texture FR
// fitted to the 542 manual p.6 plot (Tape Effect Disengaged, Silk Red/Blue Max Texture re No Silk), digitised at 200 dpi
// (tests/ref/digitise.py, fit_silk.py, silk_fit.json; plot read +-0.3 dB). H(s) = K prod (1+s/wz)/(1+s/wp), 3 real sections.
// Red rms 0.035 / max 0.138 dB, Blue rms 0.021 / max 0.080 dB, 10 Hz-30 kHz.
inline constexpr double kSilkKdB[2]={-4.55941,-3.78579};
inline constexpr double kSilkZHz[2][3]={{35.9072,5.21658,4024.15},{5.8997,89.1989,35728.3}};
inline constexpr double kSilkPHz[2][3]={{37.9975,9.95891,4947.86},{11.6167,69.4054,33232.8}};
// Texture: Silk = No Silk * (1 + t (H - 1)), t = Rref / (P + Rref), P = P4 log-law rheostat [I, kept from SILK C V1 values:
// Rref Red 15k, Blue 13k, P4 100k -> t(min) 0.13 / 0.115]. No 542 data for intermediate Texture.
inline constexpr double kSilkRref[2]={15000,13000},P4=100000;
// P4 log law [I, = HW hand calc silk_hand.py, assumed A-curve 10 % @ 50 %]: R = P4 (81^(1-x) - 1) / 80, x = rotation.
inline constexpr double kTexBase=81.0;
// SILK colour stage [T] (UNVERIFIED, DSP-only; HW SILK C V1 is FR-only, decision 2026-11-15). Mechanism (RND: Silk
// reduces NFB on the output transformer, Red/Blue shape which band's harmonics come through; Greaves/511: Texture also
// sets a DC bias on the primary -> H2): the HW Silk branch signal d = (G_silk - G_off) x passes a biased soft saturator
// with unit small-signal gain, so the approved SILK C V1 FR is unchanged at low level. Output volts (XLR, +22 dBu = 1 FS).
// kSilkVs: closed form from one surrogate anchor, RND 511 spec "Texture max, 100 Hz, +20 dBu, 2 %, mostly 2nd"
// (Red, tape off; tests/ref/silk_anchor.py, 0.3.0 H). kSilkBias: assumption (H2-dominant); bias law b = kSilkBias Rref/(P+Rref).
inline constexpr double kSilkVs=4.2041,kSilkBias=0.5,kSilkDcHz=5.0;
// OPA2134 swing [I, kept from VDLTS500 0.1.2]: U3b/buffers 13.0 V (TS500 setup-guide TP2 anchor), other stages 14.5 V.
// HW SPICE proxy clips every stage at 14.5 V; with SW1 HI the clamp keeps U3b below 10.5 V at +12 dBu (CLAMP_HI.csv).
inline constexpr double kRailBufV=13.0,kRailOpV=14.5,kRailKnee=0.9;
// Loaded T2_DRIVE swing [S/I]: R43 reflects 1 k / 2^2 = 250 ohm.
// Include the 11.2 k Silk-Off feedback load. The 32 mA sink limits the negative swing.
inline constexpr double kOutLoadG=kT2*kT2/1000.0+1.0/(R39+R40);
inline constexpr double kOutSinkA=0.032,kOutSeriesR=33.0;
inline constexpr double kOutNegV=kOutSinkA/kOutLoadG;
// Positive limit solves Vbase = Vout + Vbe + 33*(Isink + Vout*Gload).
// 0.75 V is an approximation for the fixture NPN near the positive limit.
inline constexpr double kOutPosV=(kRailOpV-0.75-kOutSeriesR*kOutSinkA)/(1.0+kOutSeriesR*kOutLoadG);
inline constexpr double kOutKnee=0.99;
// SILK transformer knee [T] of 0.5.0/0.6.0 removed in 0.7.0 (no reference data; active only above 0 dBFS).
// T1 LF corner unknown: 1 Hz DC block stand-in [I]
inline constexpr double kInputDcHz=1.0;
// HD1 core, TARGET-FIT layer [T] (UNVERIFIED; decision 2026-11-15: saturation law, Rayleigh dropped because it expands
// the output +1.7..+4.8 dB at 0 dBu, against the 542's constant-level SATURATION). Memoryless saturation of the coil
// current share: flux error y(h) = (tanh(k h) - k h) / k, h = 1 at the LF coil current of a U3b clip. k fitted to the
// 542 spec-table THD at SAT MIN (manual 775-00016 Rev B2 p.4), tests/fit_core.py -> FIT_CORE.json.
inline constexpr double kCoreK=2.2457;   // tests/fit_core.py 2026-11-15, 96 kHz: rms 0.265 decade (FIT_CORE.json)
// Core stays ON by product decision. The flux correction is weighted by
// R19 / (R19 + P3B) to preserve the SAT MIN anchor and limit SAT MAX loss.
// This weighting is a target-layer voicing choice, pending HD1 bench data.
inline constexpr double kCoreWeightScale=R19/kHd1C;
}}
