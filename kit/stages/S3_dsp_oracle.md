# S3 — Dịch Oracle DSP (`ROLE: DSP · 4a`)

## Vào
- Netlist đã lock từ S1/S2 + `sync_map.tsv` + `<models.lib>`.

## Bước
Từ thư mục Project, `NL="<net> --models spice/models.lib --map sync_map.tsv --in <IN> --out <OUT>"` (+ `--set SW1=HI,P1=0.3`: pot vào C++; nhiều cấu hình `--config "A=..;B=.."`).
1. `gmk.py audit-diff $NL --levels -10,0,10` (dk vs ngspice) + `audit-mutate <net> --board <B>` (`20/20 CAUGHT`).
2. C++ = Oracle (WP6): `gmk.py dk verify-cpp $NL --fs 48000 --os 4 --oracle-spice`: `-Werror`, null `<= -120 dB`, `fails == 0`, gain/H2..H7 vs ngspice.
3. Nền sản phẩm: `gmk.py dk bridge $NL --outdir dsp --name <ns>` → `python3 dsp/run.py check` (5/5). Gate: `- dsp: dsp/source/<ns>_dk.h@<B>` (STALE khi netlist/`.model`/map đổi).
   - DSP tay theo `net::`: `gen_consts.py` → `net_consts.h`, khai vào `dsp:`.
4. FR `dk ir` vs `ac` (`ear`); THD `dk thd` vs `spice thd` (biến áp `dk fit --param T1_SAT`); comp `dk gr` vs `spice gr`.
5. Tách Lớp mạch và Lớp target-fit (gap, `UNVERIFIED`, bật/tắt được).
6. Mức: bridge quy ước 1.0 FS = 1 V tại `--in`/`--out`; 0 dBFS ↔ dBu chốt ở S4. Kiểm cực tính pha.

## Ra
- `dsp/source/<ns>_dk.h` + `gmk_dk_runtime.h` + `CompModel.h` (bridge), `check` PASS (0 `SHADOW`, không STALE), `dsp/run.py check` 5/5.
- `dk verify-cpp --oracle-spice` PASS.

## Cấm
- Không sửa netlist ở vai DSP; lỗi mạch ghi 1 dòng dưới `## Trả lại từ DSP` trong `DECISIONS.md`.
- Không gõ tay trị số; mảng sinh script bọc `// gmk:off ...` ... `// gmk:on`.

## Xử lý kẹt
- `SHADOW`/`STALE`: chạy lại `gen_consts.py` / `dk emit` đúng netlist mới nhất.
- Newton fail / lệch `spice`: kiểm rails `V+`/`V-` trong `sync_map.tsv` hoặc tăng `--ppc`.
