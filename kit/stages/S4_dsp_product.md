# S4 — Rút gọn Model sản phẩm (`ROLE: DSP · 4b`)

## Vào
- Oracle DSP đã qua S3 (`null <= -120 dB`, `dcok`, `fails == 0`) + benchmark CPU từ `dk verify-cpp`.

## Bước
0. **Baseline:** đo Oracle (DK C++, không phải phần cứng): `dk verify-cpp <net> ... --fs 48000|96000|192000 --os <N> --bench-sec 0.5`, mỗi `--fs` một lần, lấy dòng `CPU` (ns/spl, `% @fs`, `x RT`, `newton`). Chốt ngân sách CPU với người dùng; bảng CPU vào `DECISIONS.md`, output lưu `cpu*.txt` cho Gate (S5).
1. Tối ưu theo lợi/chi phí (**dừng** khi lợi CPU `< 5%`):
   - Bậc 1 (trùng bit): gộp hằng số, precompute ma trận, bỏ nhánh thừa.
   - Bậc 2 (dưới ngưỡng tai): `--linearize REF,...`; kiểm `gmk.py ear oracle.wav product.wav --null <ngưỡng>`.
   - Bậc 3 (vùng GHI): `abx make` / `abx score` (`>= 12/16`).
   - Bậc 4 (nghe ra): người dùng duyệt trước khi giữ.
2. `gmk.py audit-4b $NL` (như S3) `--dsp dsp --levels <d1,d2,d3> [--params '{"drive":0}']`: render qua `Engine` plugin (bù PDC), so Oracle 8x: null, gain tuyệt đối (> 0.5 dB = SỬA), THD; +1 negative control FAIL (vd `--params '{"output":1}'`). SAT base: thêm `--vfs-in/--vfs-out` (V/FS). WAV ngoài: `--product`.
3. Đo lại CPU cùng máy/`--fs`/`--os`; bảng CPU vào `DECISIONS.md`.
4. Adaptive OS theo host (`4x/2x/1x` @ `48/96/192k`), kiểm aliasing `15 kHz`, PDC, ổn định mọi preset/pot.
5. Build VST3/AU và chạy `pluginval` (strictness >= 5).

## Ra
- Bảng CPU trong `DECISIONS.md` (trước/sau: `ns/spl`, `% CPU`, `x RT`), `ear --null` / `abx`.
- Build VST3 sạch warning và `pluginval` PASS.

## Cấm
- Không ghi "xong" khi chưa build VST3 và chạy `pluginval`.
- Không cắt mù làm sai DC hoặc lệch ngưỡng tai khi chưa có `ear`/`abx`.

## Xử lý kẹt
- Aliasing cao ở `15 kHz`: tăng `--os` (4x/8x) hoặc lọc anti-aliasing quanh khâu phi tuyến.
- `abx` phân biệt được (`>= 12/16`): hoàn tác bước đó hoặc tăng Newton/`--os`.
