# fixtures (dữ liệu hồi quy cho selftest / check)

```
fixtures/ts500_golden   golden TS500 (BOM.csv, netlist/, audit/)
fixtures/ts500_r2       netlist R2 (TS500.net, MODES.tsv) + BOM.csv R2
fixtures/vdl542t_0_8_2  ModelData.h (header DSP VDL542T 0.8.2) + sync_map.tsv
fixtures/demo           Project mau cho gmk check (DECISIONS.md Gate, REPORT_R2.md, net_consts.h sinh tu R2)

Lenh (tu thu muc goc cua zip):
  python3 kit/tools/gmk.py selftest                      # PASS (ac vs closed form + demo gate)
  python3 kit/tools/gmk.py check --root fixtures/demo    # PASS
  python3 kit/tools/check_sync.py fixtures/ts500_r2/TS500.net fixtures/vdl542t_0_8_2/ModelData.h fixtures/vdl542t_0_8_2/sync_map.tsv --board MAIN
      # FAIL 22 SHADOW (dung: tri so go tay trong VDL542T 0.8.2; v0.3.8 bao PASS 42)
  python3 kit/tools/gmk.py ac fixtures/ts500_r2/TS500.net --board MAIN --in IN_HOT,IN_COLD --out DRIVE_OUT --set P1=0.5
      # 1 kHz -8.249 dB = BYPASS donor -8.265 + 0.016 dB; P1=0/1: -12.32/+12.34 dB quanh tam (ModelData.h ghi +0.02, -12.3..+12.4)
```
