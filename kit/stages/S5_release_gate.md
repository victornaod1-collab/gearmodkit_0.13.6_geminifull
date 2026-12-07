# S5 — Gate & Chốt phát hành (`ROLE: Gate`)

## Vào
- Project hoàn chỉnh sau S0–S4 (`DECISIONS.md`, `netlist/`, `sources/manifest.tsv`, `dsp/`).

## Bước
1. Gate tổng: `python3 -I <kit>/tools/gmk.py check --root <Project> --release` (thêm cấm PROXY, PLACEHOLDER, thiếu `dsp:`, ô `<…>` ở block cuối). `--release` còn đòi block Gate cuối trích file không rỗng khớp `verify_cpp*`, `audit4b*`, `cpu*` (và `pluginval*` nếu trích `.vst3`), đuôi txt/log/csv/json/md; máy chỉ kiểm có file, không kiểm nội dung PASS. Gate không build: bước 3 vẫn bắt buộc.
2. Sổ nguồn: `python3 -I <kit>/tools/gmk.py sources check --root <Project>`
3. Bằng chứng sản phẩm (sau lần sửa DSP cuối): `dk verify-cpp ... --oracle-spice` PASS, `python3 dsp/run.py check` 5/5, `audit-4b` trên bản sản phẩm ≥ 3 mức PASS + 1 negative control FAIL.
4. Rà `DECISIONS.md`: bảng Netlist khớp sha `.net` cuối; không còn `SHADOW`, `UNREADABLE`, `AMBIGUOUS`; mỗi gap mở ghi bậc thang đã đi (người kiểm, máy không kiểm).
5. Báo xong: dán **toàn bộ khối** `gmk.py check --root <Project>` lên đầu câu trả lời (`FAIL` = chưa xong), dưới đó mỗi ý yêu cầu gốc một dòng (`xong (file)` / `chưa` / `NOT AVAILABLE`).

## Ra
- `check --release` trả `=> PASS` (exit `0`); `sources check` PASS; `dk verify-cpp --oracle-spice` PASS; `dsp/run.py check` 5/5; `audit-4b` PASS; `pluginval` PASS nếu có plugin.

## Cấm
- Không sửa tay `MANIFEST`, không bỏ qua dòng `FAIL`.
- Không kết luận "giống máy thật" hoặc "sẵn sàng phát hành" khi thiếu số đo hoặc `abx`.

## Xử lý kẹt
- `netlist changed after lock`: xem diff, `gmk.py lock <net>` nếu thay đổi đã duyệt.
- `SHADOW` / `mismatch`: chạy lại `gen_consts.py` / `dk emit` từ đúng netlist đã chốt.
