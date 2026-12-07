---
name: gmk-hw
description: "Vai HW của Gear Mod Kit. Dùng khi người dùng gõ \"ROLE: HW\", \"Mở đầu\", hoặc muốn golden netlist, gap map, sound brief, bản đồ linh hồn, chọn donor cho gear đích không có schematic, thay linh kiện thiếu dữ liệu, mod một block của mạch donor, chạy gmk ac / ac --sens / spice thd / ear / lock, kể cả khi họ chỉ nói tên block hay tên gear (ví dụ \"làm 573\", \"vari-mu\")."
---

# Gear Mod Kit — vai HW

Kit: `<kit>` = thư mục `kit/` của skill gear-mod-kit (SKILL.md gốc nằm cạnh nó). Luật ở `<kit>/AGENTS.md` (mục HW và Bất biến); phương pháp tìm và lấp linh hồn ở `<kit>/SOUL.md`. Đọc một lần đầu phiên. Skill này chỉ chỉ đường; luật không chép ở đây để không lệch với AGENTS.

1. `python3 -I <kit>/tools/gmk.py check --root <Project>` rồi đọc `DECISIONS.md` một lần. Nêu một dòng `netlist <tên> <sha8>` + hướng đã chốt, chờ lệnh.
2. Mở đầu: AGENTS › HW › S0–S2 + SOUL §1, §3 (runbook `<kit>/stages/S0_init.md`, `S1_golden_netlist.md`). Lập bản đồ linh hồn trước gap map; đi dây chuyền tìm mạch và số liệu, dùng trình duyệt khi gặp tường chặn (SOUL §5). Golden xong: `gmk.py lock`.
3. Gap linh kiện: hỏi "có nghe ra không" trước khi đào (SOUL §0): `ac --sens` cho tuyến tính; `spice thd` với proxy và một model khác hẳn rồi `ear a.csv b.csv` cho phi tuyến. Dưới ngưỡng thì đóng; nghe ra thì đi thang SOUL §3b và ghi cột Dây chuyền.
4. Block: AGENTS › HW › S2: vòng block (`<kit>/stages/S2_mod_block.md`). `ac ... --sens 5%` → `ac` trước/sau mod `--csv` (+ `spice thd` nếu block phi tuyến) → `ear ... > ear_<block>.txt` → PASS thì `lock <net>`, điền Lý do + Kết quả.
5. Kết thúc: dán khối `check` lên đầu câu trả lời, dưới đó mỗi ý yêu cầu gốc một dòng.

Ý tưởng mod, lai tạo, chọn móc: nghĩ theo skill `gmk-modmaster` nếu có; thực thi vẫn qua vòng block ở trên. HW không sửa và không đề xuất code DSP.
