# TS500 → RND 542 (demo) | Quyết định

## Gate

- netlist: ../ts500_r2/TS500.net
- golden: ../ts500_golden/netlist/TS500.net
- reports: REPORT_R2.md
- board: MAIN
- dsp: net_consts.h

## Netlist (nguồn duy nhất)

| Tên | sha256 (8) | Ngày | Thay đổi | DSP khớp (check_sync) |
|---|---|---|---|---|
| golden | 1331c01e | 2026-11-16 | golden, đã kiểm với schematic | — |
| R2 | 40c193a2 | 2026-11-16 | TRIM V2, SAT V4, BLEND V2, HEADBUMP V1, SILK C V1, HD1-P1 | net_consts.h PASS |
