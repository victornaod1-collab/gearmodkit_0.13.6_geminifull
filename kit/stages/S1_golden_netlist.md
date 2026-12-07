# S1 — Golden Netlist & Kiểm chứng phần cứng (`ROLE: HW`)

## Vào
- Schematic donor + BOM + bảng chân + `DECISIONS.md` từ S0; `kit/models/audio_std.lib`.

## Bước
1. Dựng `netlist/<MÁY>_R1.net` đúng `.section <BOARD> 1` và pin (`R/C/L`, `NPN/PNP`, `NJF/PJF`, `TRIODE`, `OPTO`, `XFMR`, `OPA*`).
2. Đối chiếu BOM & dây nối:
   - `python3 -I <kit>/tools/gmk.py bom-diff <net> <BOM.csv> --board <B> [--allow REF:NET=BOM,..] [--ignore REF,..]`
   - `python3 -I <kit>/tools/gmk.py wire-diff <net> <groups.txt> --board <B> [--pins PINS.csv] [--modes MODES.tsv]`
3. Kiểm điểm tĩnh DC:
   `python3 -I <kit>/tools/gmk.py op-compare <net> <tp.tsv> --mode dk --models <lib> --map <map.tsv>`
4. Triage `## Gap` (hỏi "nghe ra không" trước khi đào):
   - Tuyến tính: `gmk.py ac <net> ... --sens 20%`
   - Phi tuyến: `gmk.py spice thd` (proxy vs model) + `gmk.py ear a.csv b.csv`
   - Dưới Bỏ qua → đóng gap; nghe ra → thang 6 bậc (`SOUL.md` §3b), `fit_curve.py` nếu cần.
5. Model nghe ra mà `* gmk: VERIFIED` chưa có đường cong: `python3 -I <kit>/tools/gmk.py curve-check <lib> <MODEL> <data.csv> --kind diode|zener|bjt|jfet|triode [--pol N|P]` (lệch > 10% thì `fit_curve.py` hoặc hạ `UNVERIFIED`).
6. Khóa Golden Netlist: `python3 -I <kit>/tools/gmk.py lock <net> --root <Project>`

## Ra
- `netlist/<MÁY>_R1.net` đã lock (SHA256 trong `DECISIONS.md`).
- `bom-diff`, `wire-diff`, `op-compare` PASS (`--allow` ghi lý do); gap mở ghi bậc thang `SOUL.md` §3b.

## Cấm
- Không sửa code DSP; không giữ `SHADOW` hay node hở không rõ nguyên nhân.
- Không đóng gap nghe được khi chưa chạy `ear` hoặc chưa có nguồn `VERIFIED`.

## Xử lý kẹt
- Lệch `op-compare`: kiểm tra chân `V+`/`V-` trong `sync_map.tsv`, hoặc `--mode spice`.
- Thiếu `.model`: dùng `audio_std.lib` hoặc `fit_curve.py diode|zener|bjt|jfet|triode`.
