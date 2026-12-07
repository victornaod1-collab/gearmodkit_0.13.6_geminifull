# SAT Base agent contract

Goal: research/design/write one hardware's SAT sound, reuse this runtime, read existing REPORT to check/improve the implementation. No COMP work here.

1. Read project-specific instructions, REPORT and current source first. Demo tables are not measurements. Missing hardware identity, approved topology or necessary metadata: ask; never invent.
2. Research manual/manufacturer sources before locking topology. Existing user-approved topology remains authoritative. Distinguish verified, measured, approximated and unknown.
3. Keep transport/JUCE shell/parameter IDs and established gates. Write sound in RawBlocks.h and model-specific headers; change base only when the design requires it, record why. Keep two 4x samples of raw-path latency or explicitly revise/verify PDC.
4. No fitting, optimizer or automatic model selection. No raw dry/wet request when the existing reader/REPORT covers the question. Use the separate Stimulus workflow for missing evidence.
5. ModelData.h and Compensation.h are compile-time runtime data. Initial model: diagnostic unity/half-gain clamp with ADAA2; compensation: zero dB. Replace/calibrate deliberately for the device; do not claim auto loudness compensation has been calibrated.
6. No allocation/deallocation, ownership changes, locks or I/O in processBlock/callees. Fixed storage; prepare/reset outside processing. Validate model bounds and finite state/output at supported rates/drive.
7. Run `python run.py check`; build with local JUCE when available. Existing runtime checks are smoke/RT evidence only. Hardware matching and aliasing require their actual measurement checks; no invented PASS, new arbitrary gates or relaxed criteria.
8. Preserve original captures/baselines. Work in a new project. Report only changes, executed checks and unresolved items. Update a <=15-line HANDOFF once at a meaningful milestone.
