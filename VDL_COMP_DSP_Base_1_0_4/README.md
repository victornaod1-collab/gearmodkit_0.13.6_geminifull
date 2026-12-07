# VDL COMP DSP Base 1.0.4

COMP runtime + JUCE/VST3 shell + predict/compare/alias. Separate from SAT and Stimulus. Included feedforward peak model is a diagnostic demo, not hardware emulation.

Project mới: `COMP_BASE.bat new MyComp Mcp1`. Trong project đó dùng `COMP_BASE.bat check`, rồi `COMP_BASE.bat build --juce C:\JUCE` khi có môi trường build.

Python 3 + Visual Studio C++ workload. Native check uses standard library only. Build needs CMake on PATH + local JUCE; no portable Python/Projucer required. Generic parameter editor included. New projects never overwrite existing folders.

## Retained runtime

Active 2x A-stage halfband, 69-host-sample PDC for zero-delay model, smoothed Drive/Output/Mix, aligned dry, bypass fade with wet state kept alive, mono/stereo, optional external SC. Detector, feedback closure, gain law, timing, memory and stereo-link policy belong to CompModel.h.

Plugin, offline prediction and native checks now call the same Engine -> Block -> CompRuntime. Params.h supplies the plugin parameter list; invalid metadata/mismatched demo mapping fails compilation. A replacement model updates ModelTargets, Params.h and Block::targets together; PluginProcessor does not hard-code model IDs/count anymore.

No bundled DocDerr reference projects, fitting, model selection, SAT-only bridge or archived measurement reports. Filters/transport unchanged. 2x is a starting choice, not a proven alias budget for every model. No FET/opto/vari-mu circuit, lookahead buffer, multiband or M/S is supplied.

## Existing REPORT workflow

```text
python tools/diagnostics.py predict --out results/prediction
python tools/diagnostics.py alias --smoke --out results/alias
python tools/diagnostics.py predict --protocol c3 --reader PATH_TO_COMP_STIMULUS/reader --stim PATH_TO_COMP_STIMULUS/stimulus --out results/c3
python tools/diagnostics.py compare results/c3/PREDICTION.json EXISTING_C3_REPORT.txt --out results/compare
```

Use COMP Stimulus 1.0.5 (C3, C3L or C3S dry); no R13/legacy folder is needed. Predict/alias need NumPy; C3 needs the separate reader's NumPy/SciPy/SoundFile. No automatic dependency installation here. Controls: --params PARAMS.json, keyed by Params.h IDs. Use values representable by host control steps; step snapping is not emulated by the probe. Offline prediction currently uses internal SC; host external-SC routing is separate coverage.

Compare requires matching definitions/stimulus/settings; tones cannot be equated to C3. No fitting, normalization, extra capture or tolerance changes. Without approved policy, acceptance stays NOT RUN. Alias tool screens nonharmonic spurs, not alias-only energy.

## Limits / evidence

Model prepare runs at 2*hostRate; processFrame runs per 2x frame. kLatencyOs declares actual model delay, which the model implements; it must be even. Total dry/PDC capacity: 4095 host samples. Model controls update at block rate; target-specific smoothing remains model work. No cross-thread GR meter is supplied.

VERIFICATION.json records this release's actual checks. CHECK_RESULTS.json is refreshed by check. Original package evidence is not auto-copied as a new project's PASS. Callback parity/RT test exists in CMake but has not been executed here. Windows/MSVC/JUCE/DAW/pluginval/state recall and external-SC host acceptance remain NOT RUN. Internal beta until target-machine checks complete; no company-wide release or hardware-fidelity approval.
