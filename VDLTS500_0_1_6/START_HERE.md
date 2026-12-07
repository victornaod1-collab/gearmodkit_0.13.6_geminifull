# VDLTS500 0.1.6 — START HERE (cho agent/app khác)

**Là gì:** plugin JUCE/VST3 (V Doan Audio) mô phỏng Sound Skulptor TS500 (tape simulator, 500 series). Gốc: SAT-base (xem README.md, UPSTREAM_SOURCE.json). Chưa build VST3 trong môi trường nào có JUCE.

**Goal (user, cố định):** nghe giống máy TS500 thật nhất, ngưỡng = tai người; linh kiện chi tiết dưới ngưỡng tai thì bỏ. Ưu tiên: hành vi nghe → CPU thấp → khớp số. Thiếu data linh kiện = coi như hết hàng: thay bằng linh kiện tương đương có tên, nhãn UNVERIFIED/SUBSTITUTE, không để trống.

**Ngôn ngữ/phong cách user:** tiếng Việt ngắn, kết luận trước, thuật ngữ kỹ thuật tiếng Anh. Không bịa bằng chứng. Không thêm thủ tục nặng, không đổi âm thanh khi chưa được yêu cầu, không hỏi lại điều đã chốt.

## Đọc theo thứ tự
1. `DECISIONS.md` — sổ chung: netlist (sha256 1331c01e), đích đo, gap, từng block, CPU, việc trả cho HW.
2. `HANDOFF_TS500.md` — 10 dòng trạng thái.
3. `docs/TS500_HW_EVIDENCE_FORUM.md` — số đo máy thật (forum Sound Skulptor); bench dùng chúng.
4. `netlist/TS500.net` — nguồn duy nhất cho trị số linh kiện (golden r2). Bản chép từ text Project; sha là của bản chép.
5. Quy tắc quy trình đầy đủ: Gear Mod Kit `AGENTS.md` v0.3.8 nằm trong Claude Project "SoundSkulptor TS500" (`gear_mod_kit/AGENTS.md`), không trong zip.

## Trạng thái (2026-12-01)
- Model: T1 (OEP Z3002) → DRIVE → pre-emphasis → clamp Lo/Mid/Hi → U3b → HD1 (cuộn lõi sắt) → playback → head bump → LP → de-emphasis → P2 → class A (Q1/U13) → T2. 4× oversampling, ADAA, PDC 76.
- Đã chạy lại 2026-12-01: `tests/bench_jpk.cpp` 23/23 gate PASS (số đo máy thật); `tests/product_test.cpp` 19 PASS/0 FAIL; `tests/check.py` PASS; `tools/check_sync.py` PASS 36 hằng; CPU ≈ 0.05 s/s âm thanh.
- Quyết định chốt: `kHd1CoreFit=true` (lõi HD1 tanh, fit theo số đo, UNVERIFIED, tắt được). Rayleigh η=0 (thử 0.05: CPU +9%, user không yêu cầu → bỏ).
- NOT RUN: build VST3/JUCE, pluginval, DAW, nghe thử. Gap mở: T2 part (không rõ), HD1 trên TP2 6 VAC và mức rất thấp, tải sau T2 (giả định 10 kΩ), đường cong Z2V4.

## Chạy kiểm (g++ ≥ C++17, Python 3)
```
g++ -O2 -std=c++17 -Isource tests/bench_jpk.cpp -o bench && ./bench          # kỳ vọng: RESULT PASS (0 gate failures)
g++ -O2 -std=c++17 -Isource tests/product_test.cpp -o prod && ./prod         # kỳ vọng: 0 FAIL
python3 tests/check.py                                                        # RT-safety + bypass PDC
python3 tools/check_sync.py netlist/TS500.net source/ModelData.h --board MAIN # kỳ vọng: PASS 36 constants
```
## Bước tiếp theo duy nhất
User build VST3 + pluginval trên máy, nghe kiểm, release checklist → đóng băng. Mở lại chỉ khi có lỗi đo/kỹ thuật/hành vi nghe cụ thể.

## Bản đồ file
`source/` DSP + plugin (ModelData.h hằng số; Ts500Circuit.h khối mạch; RawBlocks.h chuỗi tín hiệu; DspCore.h engine) · `tests/` bench, product test, RT check, kết quả `*.txt/json` · `tools/` check_sync, compiler · `netlist/` · `docs/` bằng chứng · `CMakeLists.txt`, `Project.jucer` build.
