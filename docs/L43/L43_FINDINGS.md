# L43 — kết quả dở dang (07/12 ~10:55). CHƯA áp patch nào lên cây kit; patch chưa qua selftest.
## Kết luận đo được
1. H2 Oracle (-56,9 dBc @-10 dBu) sinh tại node SAT_CLAMP (probe_h2.py: DRIVE/PREEMP sạch < -150 dBc). KHÔNG phải hành vi máy.
2. Gốc: dk.py Devices.eval (dòng ~333) + gmk_dk_runtime.h (~278): số hạng breakdown zener ibv*er0*expm1(-v/vb) cũng chạy ở v>0 -> dòng thuận giả tới ~1 uA
   (Z2V4: +0,2 V -> 6e-7 A; ngspice gốc DC sweep: 2,3e-11 A). Giả thuyết IS của 1N914 là nguyên nhân: SAI (đo IS x0,1 / x10: H2 -65,7 / -55,8).
3. Vá "chỉ áp khi v<0" (L43_dk_py.patch, L43_runtime_h.patch): audit-4b -20/-10 dBu BỎ QUA (H2 Oracle -133); 0 dBu H2/H3 hết SỬA, còn H4 -71,9 vs -83,3 (ngưỡng -72) -> SỬA.
   Bằng chứng: audit4b_L43_dkfix_only_*.txt
4. H4 còn lại do gối ngược card Z2V4 (BV2,2 IBV20m NBV8,6 = "fit giới hạn datasheet") quá mềm so với hằng số sản phẩm. bench_jpk: card ngược -> SAT Hi/Lo -3,73 dB vs hw -2,50 (FAIL, tol 0,5);
   thuận (Zf, 1N914) lấy từ card vẫn PASS 23/23 (Hi/Lo -2,17). => số đo JPK bác gối ngược của card.
5. Ứng viên: card Z2V4 BV=2.6512 IBV=20m NBV=8.3976 (= hằng số sản phẩm kZrI0 1e-7, kZrVn 0.2172) + ModelData.h kZf/kD914 = card (L43_models_lib.patch, L43_ModelData_h.patch).
   Kết quả audit-4b của ứng viên: audit4b_L43_candidate_*.txt (nếu file trống = chưa chạy xong).
## Việc còn lại (theo thứ tự)
a. Đọc audit4b_L43_candidate_*: 0 dBu hết SỬA? Nếu có -> tiếp b. Nếu không -> chỉ giữ vá dk.py và ghi DECISIONS.
b. Sửa deck ngspice (gmk.py ~dòng 691-696): anti-parallel diode D_R cũng có dòng thuận giả -> thay bằng B-source chỉ v<0; nếu không test_zener_knee / test_dk_newton_zener (so dk vs spice) có thể lệch.
c. Test mới FAIL trên dk.py cũ / PASS mới: i(Z2V4, +0,2 V) < 1e-9 A (cũ 6e-7); i(-1 V) ~ -9e-5 A (không đổi). Nối vào selftest.
d. selftest (python3 -I kit/tools/gmk.py selftest), version --write, MANIFEST, CHANGELOG; ghi AGENT_ERRORS #101 (L31 "same I-V" sai ở chiều thuận).
e. Chạy lại: audit-4b r5 (3 mức), dk verify-cpp, bench_jpk 23/23, product_test, CPU; cập nhật DECISIONS (models.lib Z2V4 = UNVERIFIED, gối ngược fit theo JPK SAT ratio, dòng Gap).
Lưu ý: đổi models.lib là đổi baseline Oracle -> báo Thang. Lệnh audit-4b: xem header tests/audit4b_TS500_mode1_r3.txt (--vfs-out 51.9).

## Cập nhật 10:58: ứng viên (card Z2V4 mới + ModelData kZf/kD914=card + vá dk.py): -20 và -10 dBu = BỎ QUA (null sau bù -68,3 / -78,1 dB). 0 dBu: chưa chạy xong, chạy lại riêng.
