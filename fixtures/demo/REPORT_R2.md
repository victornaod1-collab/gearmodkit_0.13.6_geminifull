# TS500 → RND 542 (demo) | R2 gộp các block | netlist R2 40c193a2

## Thay đổi

| Ref | Cũ → mới | Node | Lý do / nguồn |
|---|---|---|---|
| R1, R2 | nối lại IN_SPLIT | T1_SEC ↔ DRIVE_IN_SUM | TRIM V2 |
| R3/R4, R60 | 3k, 4k22 | U1 | TRIM V1/V2 |
| P2, SW2b, U12, U2 | BLEND/SAT | — | BLEND V2, SAT V4 |
| P3, R65, R66, R19 | SAT pre-gain, replay gang | — | SAT V4 |
| R26, C30, C32, C36 | 18k, 180n, 12n, 1n | HEADBUMP | HEADBUMP V1 |
| R35, RV1 | 5k6 + 10k@1k5 | DEEMP | BLEND V2 |
| HD1 | HD1-P1 | HEAD_NODE | placeholder [I] |
| P4, SW5a, SW5b, R61–R64, C66–C68 | SILK C V1 | U12a NFB | SILK |

## Yêu cầu

| Yêu cầu | Bằng chứng | Trạng thái |
|---|---|---|
| Mọi ref đổi có trong report | gmk check → audit --report | PASS |
| Header DSP sinh từ netlist | gen_consts.py → net_consts.h, check_sync | PASS |
| TRIM span ±12,3 dB quanh tâm | gmk ac P1=0/0.5/1 → −12,32 / +12,34 dB | PASS |
| SPICE transient tầng clamp | ngspice không có trong workspace | NOT RUN |
