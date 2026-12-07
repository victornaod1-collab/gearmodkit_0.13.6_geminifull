# S2 — Vòng Block Mod (`ROLE: HW · <block>`)

## Vào
- Netlist đã lock từ S1 (`netlist/<MÁY>_R<k>.net`), `sync_map.tsv`, `<lib>`.
- Đích nghe được của block (từ Sound Brief / đề xuất `gmk-modmaster`).

## Bước
1. Tính tay trước (`đích ← thay đổi`, ghi rõ node và lý do kỹ thuật).
2. Xác định móc độ nhạy trên netlist gốc:
   `python3 -I <kit>/tools/gmk.py ac <net_old> --in <IN> --out <OUT> --board <B> [--map <map>] [--set <S>] --sens 5%`
3. Chụp baseline trước khi sửa:
   - Tuyến tính: `python3 -I <kit>/tools/gmk.py ac <net_old> ... --csv pre.csv` (thêm `--close REF:A-B` nếu có phần tử OPEN trên đường tín hiệu).
   - Phi tuyến / compressor: `dk thd` hoặc `spice thd` (và `dk gr` / `spice gr` nếu là compressor) → `pre_nl.csv`.
4. Sửa netlist sang bản mới `<net_new>` (chỉ sửa đúng block đang làm) và chạy lại bước 3 → `post.csv` / `post_nl.csv`.
5. Chấm tai người (nghe ra mới giữ):
   `python3 -I <kit>/tools/gmk.py ear pre.csv post.csv > ear_<block>.txt`
6. Đạt mục tiêu thì khóa bản mới và cập nhật Lý do + Kết quả trong `DECISIONS.md`:
   `python3 -I <kit>/tools/gmk.py lock <net_new> --root <Project>`

## Ra
- `<net_new>` đã lock, `ear_<block>.txt` lưu kèm, bảng Netlist/Block trong `DECISIONS.md` đủ Lý do + Kết quả + nhãn bằng chứng.

## Cấm
- Không sửa nhiều block cùng lúc; không sửa code DSP từ vai HW.
- Quá 2 lần thử không đạt → **dừng**, ghi vào `## Gap` (lần 3 cần người dùng duyệt).

## Xử lý kẹt
- `ac` báo node không tới `--out`: kiểm tra `--set` vị trí công tắc hoặc dùng `--close` nối tạm phần tử OPEN.
- `ear` ra `BỎ QUA` (không nghe ra): kiểm tra lại mức drive/headroom (`0 VU`) hoặc bỏ mod.
