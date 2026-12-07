# COMP Base 1.0.4
- Baseline 1.0.1 runtime/model/filters unchanged.
- READER_CONTRACT updated for Stimulus 1.0.5 (analysis.py capture-end gate).
- diagnostics predict_c3: dry WAV path from manifest (2 lines); --stim accepts C3, C3L or C3S.
- Verified: run.py check PASS (Linux g++); predict_c3 on synthetic C3L and C3S PASS.
- NOT RUN: Windows/JUCE/DAW/state recall/external-SC host acceptance.
- Next: unchanged from 1.0.1 (Windows build + real CTest/DAW before staff-wide release).
