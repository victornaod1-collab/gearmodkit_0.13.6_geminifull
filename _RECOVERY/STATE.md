# STATE — Gear Mod Kit (viết lại 07/12 ~10:05; tin file này hơn chat)
Bản cũ (170 dòng, nguyên văn): `docs/archive/STATE_2026-12-07_0945.md`. Chỉ để tra bằng chứng, không làm căn cứ.
Quy ước (Thang 20:21, 20:23): {U} = lời Thang, luôn thắng. {A} = agent viết, chỉ là bằng chứng/đề xuất.
Mọi số ở mục 3 do phiên 07/12 ~10:00 tự chạy lại; số chưa chạy lại ghi "(báo cáo cũ)".

## 1. Kit là gì, cho ai
- **Chủ kit:** Thang, V Doan Audio (một người, tự làm R&D, code, phát hành). {U}
- **Người dùng kit:** nhóm white-box (dev plugin V Doan) làm cùng agent AI theo vai HW / DSP / Gate. {U, AUDIT_BRIEF §1}
- **Phục vụ ai cuối cùng:** người mê analog chưa có dream gear → bản DSP nghe giống gear đích nhất. (`kit/AGENTS.md` Mục tiêu)
- **Core:** netlist → ngspice + nodal DK (Oracle, offline) → C++/JUCE VST3 (sản phẩm theo khối).
  Mỗi bước có gate máy: `gmk.py check / lock / audit-diff / audit-4b / dk verify-cpp / sources / selftest`.
- **Ưu tiên:** nghe được → CPU → khớp số. Ngưỡng = tai người (`gmk.py ear`).
- **Gear sau** thường là mạch DIY trên forum/group. Bench có thể do designer đăng (JPK, TS500) hoặc người khác (DIYRE).
  → kit bắt tìm đủ loại nguồn trước khi kết luận "không có" (`gmk sources plan|log|audit`). {U 19:43}
- **Phân phối:** không qua git. Kit xong → `make_slim.py` dịch 1:1 full → slim `.zip` → Thang upload thành plugin Claude. {U 20:13}

## 2. Mục tiêu và định nghĩa "xong" {U}
Mục tiêu: kit hoàn chỉnh rồi mới phát hành cho nhóm white-box. Nghiệm thu bằng TS500 (`VDLTS500_0_1_6/`) đi trọn S0→S5,
phương án B (DK toàn mạch = Oracle offline; sản phẩm DSP theo khối; `audit-4b` bắt khớp). Nửa vời thì không phát hành.

**Kit 1.0 xong khi MỌI dòng X1–X10 có lệnh + số chạy trên cây HIỆN TẠI** (nguồn: HANDOFF §1b + §2 D1–D4, AGENTS "Sản phẩm xong khi", Thang A2):
| # | Điều kiện | Lệnh kiểm |
|---|---|---|
| X1 | selftest toàn kit rc=0, 0 FAIL | `python3 -I kit/tools/gmk.py selftest` |
| X2 | D1: TS500 gate PASS, 0 SHADOW | `gmk.py check --root VDLTS500_0_1_6` |
| X3 | D2: mỗi model nghe ra: `curve-check` ≤ 10 %, hoặc UNVERIFIED + `ear` chứng minh dưới ngưỡng | `curve-check` / `ear` từng model, ghi DECISIONS |
| X4 | D3: `audit-4b` sản phẩm ≥ 3 mức KHÔNG còn SỬA + 1 negative control FAIL; bảng CPU ns/spl, Newton TB/max, % @48/96/192k | `audit-4b --dsp`, profile |
| X5 | `check --release` PASS **và** gate chặn được bằng chứng có verdict SỬA | `check --release` + test FAIL-cũ/PASS-mới |
| X6 | Build VST3 + `pluginval` strictness 10 trên source cuối, log trong `evidence/` | cmake + pluginval |
| X7 | slim zip dựng lại từ cây cuối: selftest slim = full; `claude plugin validate` | `make_slim.py` |
| X8 | D4: phiên độc lập chỉ đọc slim zip + DECISIONS, chạy lại X2–X4, báo PASS | subagent/phiên mới |
| X9 | `docs/HANDOFF.md` §1b khớp thực tế, mọi dòng [x] có lệnh + số | đọc + đối chiếu |
| X10 | U1: Thang nghe thử. Quyết định phát hành của Thang, không chặn việc nào của agent | Thang báo |

KHÔNG phải "xong": chat đóng; selftest xanh một mình; `check --release` PASS một mình; số cũ chưa chạy lại; agent tự nói.
Sau khi xong: đóng băng. Chỉ mở lại khi có lỗi đo được, lỗi kỹ thuật, hoặc hành vi nghe cụ thể.

## 3. Trạng thái thật (đo 07/12 ~10:00, sandbox Linux, ngspice-42, trên bản chép từ máy Thang lúc 09:45)
| # | Kết quả | Bằng chứng |
|---|---|---|
| X1 | **ĐẠT.** `selftest PASS` rc 0, 207 dòng PASS, 0 NOT RUN, 6 m 30 s; không sót thư mục tạm trong cwd | `python3 -I kit/tools/gmk.py selftest` |
| X2 | **ĐẠT.** `=> PASS` rc 0; check_sync 58 hằng, 0 shadow, 0 mismatch; netlist TS500 r3 sha 278d31f2 | `check --root VDLTS500_0_1_6` |
| X3 | **CHƯA ĐẠT.** models.lib: VERIFIED 17, UNVERIFIED 27, PROXY 3 (LED, ngoài đường tín hiệu); fixture UNVERIFIED 17 (Foster HD1). Chưa có bảng chứng minh từng model nghe ra | output `check` |
| X4 | **CHƯA ĐẠT.** audit-4b r4: −20 dBu BỎ QUA; −10 dBu SỬA (H2 −56,9 Oracle / −95,1 sản phẩm dBc); 0 dBu SỬA (H2 −53,7/−65,4; H3 −81,6/−65,5). CPU chỉ có 48 kHz: 0,0715 s/s | `tests/audit4b_TS500_mode1_r4_vfs51.txt`, `tests/cpu_TS500_0_1_6.txt` |
| X5 | **LỖ GATE.** `check --release` → `=> PASS` rc 0, nhưng cùng output in `audit4b … => SỬA`. Gate cho phát hành khi audit-4b còn SỬA | `check --root VDLTS500_0_1_6 --release` |
| X6 | Cũ: Linux VST3 + pluginval strictness 10 SUCCESS ngày 06/12, trước các sửa L35–L40 → phải chạy lại | `tests/PLUGINVAL_CLOUD_LINUX.txt` (báo cáo cũ) |
| X7 | Cũ: slim 160 file ngày 07/12 sáng, trước L36–L44 → phải dựng lại | STATE cũ L22 (báo cáo cũ) |
| X8 | Cũ: D4 subagent 07/12 trước L34 (D3 FAIL lúc đó) → phải chạy lại sau X4 | STATE cũ L30 (báo cáo cũ) |
| X9 | **LỆCH.** HANDOFF §1b T3/T4 còn ghi "FAIL (6)" cũ; §1 ghi selftest 167 PASS cũ | đã sửa lượt này, xem mục 6 |
| X10 | Chờ Thang, khi Thang muốn | — |
Phiên bản: repo 0.13.5 (`kit/VERSION`, MANIFEST ok). Plugin đang cài: gear-mod-kit **0.13.4** (cũ hơn repo, đúng: chỉ phát hành sau X1–X9), continuity 0.8.0.
Sổ lỗi agent: `docs/AGENT_ERRORS.md` #1–#99, liên tục, không thiếu số.

## ĐANG LÀM DỞ (mục 4: việc mở; làm theo thứ tự, agent tự quyết, không chờ Thang; hook continuity đọc đúng tiêu đề này)
- [ ] L43 (→X4) H2/H3 sản phẩm vs Oracle ở −10/0 dBu. Tìm nguồn H2 của Oracle (stage class-A / lệch DC; P2 đã loại: đổi gain 6,5 dB, H2 không đổi).
  Nếu là hành vi máy thật → đưa vào block sản phẩm (HeadError / class A), không fit mù. Xong khi: audit-4b −10 và 0 dBu không còn SỬA,
  hoặc DECISIONS chứng minh dưới ngưỡng tai bằng `ear`.
- [ ] L45 (→X5) `check --release` phải FAIL khi bằng chứng Gate có verdict SỬA/FAIL. Test FAIL trên gmk hiện tại, PASS sau sửa; `version --write`; selftest.
- [ ] L46 (→X4) CPU TS500 đủ bảng D3: ns/spl, Newton TB/max, % CPU @48/96/192k, cùng máy; ghi DECISIONS `## CPU`.
- [ ] L47 (→X3) Bảng D2: mỗi model nằm trên đường tín hiệu TS500 → `curve-check` PASS, hoặc `ear` dưới ngưỡng; ghi DECISIONS.
- [ ] L48 (→X6) Build VST3 + pluginval strictness 10 trên source cuối (sandbox Linux; JUCE qua add_repo như 06/12). Log vào `evidence/`.
- [ ] L49 (→X7, X8) Dựng lại slim zip; selftest slim vs full; `claude plugin validate`; rồi D4 độc lập đọc zip.
- [ ] U1 (→X10) **Việc của Thang:** nghe thử bản cuối. Chỉ làm khi X1–X9 xong.
Không làm (Thang đã dừng hoặc không còn cần): phát triển thêm plugin continuity (L41, L9, L10; Thang 00:12); build Windows qua điều khiển máy Thang (L20);
đọc lại chat fe5defde (L7). Mở lại chỉ khi Thang bảo.

## 5. Luật làm việc (chỉ lời Thang; chi tiết ở `kit/AGENTS.md` + skill thang-work-rules)
- Tiếng Việt, kết luận trước, ngắn, không lặp, không tốn token, không chạy test vô nghĩa (selftest chỉ khi sửa `kit/tools/*.py` hoặc `gmk_dk_runtime.h`). {U 19:35}
- Mọi khẳng định có lệnh + số. Mỗi sửa: test FAIL trên code cũ, PASS trên code mới. "Chắc chưa?" → đã chạy / còn lại / sai đã phát hiện. {U}
- Không hỏi việc thuộc quyền agent ("no more waiting"). Chỉ hỏi thứ chỉ Thang có, gom ở mục 7. {U}
- Thiếu dữ liệu: tự tìm (repo/Project → forum designer → thread build → bench → web). Không bịa, không kết luận từ snippet. {U 19:23, 19:43}
- Trước khi nói "không làm được": thăm dò bằng lệnh (`gmk.py doctor`, `which`, `find`). Agent trước đã chạy được python, ngspice, g++, cmake, pluginval. {U 20:34, 23:27}
- Không mở rộng phạm vi, không gắn thêm vào kit khi chưa duyệt. File ghi ra phải nối vào quy trình, không "vứt xó". {U 19:58}
- Thang đang kiệt sức: trả lời ngắn, không bắt nhắc lại; Thang rời máy lúc nào cũng được, việc chạy tiếp theo file này. {U}

## 6. Môi trường và cách ghi file
- Nguồn thật: thư mục local trên máy Thang (Windows) `…\GEAR MOD\gearmodkit_0.13.4_full` + file này. Git: chỉ commit local, không push. {U 20:13}
- Phiên cloud (Cowork): không có `device_bash`. Cách làm: `device_stage_files` → chạy trong sandbox Linux (python3, numpy, scipy, g++, cmake; ngspice cài bằng apt)
  → `device_commit_files` kèm `expectedMtimeMs`, không `force`.
- Hai phiên cùng sửa một thư mục (#75): trước khi sửa dài và trước khi commit, so mtime bằng `device_list_dir`. 07/12 09:45 có phiên khác ghi STATE, TS500, gmk.py.
- 6 PDF TS500: Project 'GMK development' + bản sao có sha ở `VDLTS500_0_1_6/sources/`. Bằng chứng forum JPK: `VDLTS500_0_1_6/docs/TS500_HW_EVIDENCE_FORUM.md`.
- Lượt này đã sửa: HANDOFF §1 + §1b T3/T4 theo số đo mục 3; thêm 1 dòng đầu AUDIT_BRIEF ("trạng thái hiện tại ở STATE.md"); USER_PROMPTS thêm tin 09:42, 09:50.

## 7. Cần Thang
Không có việc nào chặn agent. Chỉ còn U1 (nghe thử), khi X1–X9 xong.

## 8. File nào để làm gì
| File | Dùng khi | Ghi chú |
|---|---|---|
| `STATE.md` | đầu mỗi phiên | trạng thái + việc mở; ≤ 150 dòng |
| `docs/USER_PROMPTS.md` | đối chiếu yêu cầu gốc | thêm tin mới của Thang ngay trong lượt |
| `docs/AGENT_ERRORS.md` | trước khi nói "không có / xong / đã đối chiếu" | chỉ thêm, không xóa; #1–#99 |
| `kit/AGENTS.md` | luật làm gear, 4 lớp Oracle, ANTI_SYCOPHANCY | đi theo kit khi phát hành |
| `docs/HANDOFF.md` | bảo trì kit; checklist §1b | §1b = danh sách nghiệm thu |
| `VDLTS500_0_1_6/DECISIONS.md` | sổ của gear TS500 | Gap, Block, CPU, Sản phẩm vs Oracle |
| `docs/AUDIT_BRIEF.md` | lịch sử 06/12 + lưu trữ | §0, §6 đã cũ |
| `docs/archive/STATE_2026-12-07_0945.md` | tra bằng chứng cũ | không làm căn cứ |
Không vào zip phát hành: STATE.md, CLAUDE.md, docs/USER_PROMPTS.md, docs/AGENT_ERRORS.md, docs/AUDIT_BRIEF.md, docs/archive/, continuity/, libs/.

## Tiếp theo
L43.
