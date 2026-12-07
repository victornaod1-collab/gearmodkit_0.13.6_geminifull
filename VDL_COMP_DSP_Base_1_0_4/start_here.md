# Research → COMP DSP

## 1. Inspect

Đọc README, handoff và source hiện tại; xác định đúng kit/revision/block. Thiếu thông tin làm thay đổi thiết kế thì hỏi đúng điểm đó. Giữ baseline/topology người dùng đã khóa; evidence mâu thuẫn phải báo nguồn/số liệu và dừng phần bị ảnh hưởng.

## 2. Nguồn mạch

Chỉ schematic trong Project Knowledge; luật chung ở AGENTS.md.

## 3. Chốt design trước coding

Ghi spec ngắn trong tài liệu project hiện có hoặc đầu model header: audio/sidechain path, FF/FB, detector domain, gain law, states/timing/program dependence, stereo linking; controls/constants có units/ranges/defaults/nguồn; unknowns và approximation; predictions cùng evidence có thể bác bỏ model. Gắn nhãn verified / measured / inferred / design_choice / unknown. RC tau không tự bằng audio attack/release; observable I/O không tự xác định topology hay vị trí stage.

Sau đó mới chọn numerical implementation: discretization, feedback delay/solver, stability, rate dependence, oversampling/ADAA khi áp dụng. Không dùng numerical trick làm bằng chứng analog circuit.

## 4. Implement trên runtime hiện có

Tạo project bằng entry trong README. Viết sound trong CompModel.h; cập nhật ModelTargets, Params.h và Block::targets cùng nhau. Demo không phải hardware model. Plugin và tools phải dùng chung Engine → Block → CompRuntime; giữ hạ tầng filters, smoothing, bypass/PDC và JUCE shell, tránh double processing. Base chỉ sửa khi target cần, ghi lý do và kiểm phần bị ảnh hưởng; không mở rộng scope/framework tùy tiện.

Model sở hữu detector/feedback/memory/solver/link và smoothing controls riêng. Runtime hiện là 2x; model tự thực hiện declared delay kLatencyOs chẵn, tổng PDC <=4095 host samples. process/reset không allocation/free, locks, I/O hoặc ownership changes; fixed storage, finite states/output. Không mặc định 2x đủ alias performance cho mọi model.

## 5. Kiểm chứng bằng evidence

Dùng REPORT hiện có để kiểm baseline; không fitting/optimizer/parameter search. Closed-form calibration cần phép đo cô lập và ý nghĩa vật lý. Synthetic self-tests/forward predictions được phép, không dùng để dò model theo reference. Thiếu evidence quan trọng: ghi UNKNOWN/NOT AVAILABLE và câu hỏi cần đo; không tự xin/khởi động reference render, capture/sweep hoặc raw dry/wet upload. Chỉ triển khai batch khi được duyệt; chat nhận REPORT, raw giữ local.

COMP Stimulus 1.0.5 cung cấp reader/ + stimulus/ (C3), stimulus_lean/ (C3L) hoặc stimulus_static/ (C3S, không A/R); không cần legacy kit. Giữ RESERVED/holdout và gates, không nới tolerance để PASS. Offline prediction hiện dùng internal SC; controls cần khớp host steps. C3 AM bracket không phải detector RC; relative gain reduction có thể gồm saturation.

## 6. Deliver

Chạy checks liên quan và build khi môi trường cho phép. Trên Windows cần kiểm JUCE callback/parity, mono/stereo/external SC, state recall và DAW/pluginval; ghi toolchain/JUCE version thực dùng. Tách native/synthetic/surrogate/hardware evidence; báo PASS / FAIL / NOT RUN / NOT AVAILABLE đúng thực tế, không tự duyệt fidelity tolerance/release readiness.

Giao complete source project; trả lời ngắn: design/nguồn chính → thay đổi → kiểm tra thực chạy → unresolved. Research chi tiết ở trong project. Không tạo tài liệu hay test trùng.
