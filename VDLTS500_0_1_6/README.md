# VDL SAT DSP Base 1.0.0

SAT runtime extracted from SAT Kit 2.3.0. Independent of COMP and Stimulus.
**Included sound is a diagnostic bounded-identity demo, not a hardware model.**

Windows: Python 3 + Visual Studio C++ workload. No pip packages or portable Python.

1. `SAT_BASE.bat new MySat Sat1` creates `projects/MySat` (choose a unique product code).
2. Give the agent that folder, the hardware identity/manual and existing REPORT. It reads `AGENTS.md`, designs and writes the sound in `source/RawBlocks.h` and model-specific headers.
3. `SAT_BASE.bat check projects/MySat` checks runtime safety and bypass PDC.
4. `SAT_BASE.bat build projects/MySat --juce C:\JUCE` builds VST3 and runs CTest. Build requires CMake and a local JUCE checkout; upstream CMake fallback remains pinned at 9.0.4. No automatic JUCE download through this command.

Double-click without arguments shows command help and leaves the error window open. GUI intentionally absent; use the DAW parameter panel. `Project.jucer` includes source files and the upstream VS2026 exporter; set your global JUCE module path before saving it in Projucer. CMake is the automated build path.

## Kept / removed

| Kept byte-for-byte from 2.3.0 | Removed from this base |
|---|---|
| Transport, 4x halfband filters, ADAA/FIR, DspCore, JUCE processor | Capture/stimulus/analyzer |
| Drive/Output smoothing, mode fade, bypass fade, 76-sample PDC | Fitting, optimizer and model selection |
| Existing bounded-curve / cubic / FIR runtime implementations | Automatic model/compensation generation and design/deliver orchestration |
| RT probes, callback probe, renderer, compiler helper | Raw capture handoff import and fixed device calibration assumptions |

`ModelData.h` supplies two **demo** modes; `Compensation.h` supplies zero-dB tables. These were missing in the original standalone template. Runtime supports project-specific replacement; it does not infer sound from REPORT. Existing curve/FIR code is reusable runtime, not an enabled fitter.

## Contract / checks

- RawBlock: `prepare(4 * hostRate, mode)` off callback; `process(sample)` at 4x rate. Model state belongs to each channel/mode; every mode remains running through crossfades.
- Engine: mono/stereo; Drive -24..+36 dB, Output -48..+24 dB; mode/bypass fades. Parameter IDs: `drive`, `output`, `mode`, `bypass`. No linked trim. Measurement flag disables reference compensation offline.
- Existing PDC assumes two internal samples of model latency (ADAA2 + Fir3, or equivalent). A replacement with different latency needs an explicit reviewed PDC change and fresh verification.
- Existing guards sanitize invalid input/controls. Agent-written DSP must keep its own state/output finite. No allocation/deallocation, locks or I/O in callback/callees.
- `check` runs lexical audits, deliberate RT guard violations, finite output across rates 44.1/48/96/192 kHz and blocks 0/1/17/64/257/8193, and exact bypass delay. JSON evidence: `tests/RESULTS.json` in the checked project.
- `renderer` compiles the original offline mono renderer: stdin/stdout native float32, rate argument plus `drive=`, `output=`, `mode=`, `bypass=`, `measurement=`. Use it with the existing measurement workflow; this base adds no analyzer or fitting loop.
- Core checks do not establish hardware fidelity, alias performance, wet-path group delay for a new model, or DAW compatibility. C-heap interception in existing probe is Linux-only. `callback_rt` executes only with a JUCE build; `.bat`, Windows VST3, Projucer, DAW/pluginval require target-machine validation.
- Preserve REPORT, its existing gates and evidence distinctions. No default calibration to +22 dBu is imposed; use the supplied capture metadata.

See the original base package's `VERIFICATION.json` for this extraction's executed checks and limitations. `UPSTREAM_SOURCE.json` records original archive and unchanged runtime hashes.
