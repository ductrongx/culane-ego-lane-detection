# E2 — Khảo sát tham số phương pháp P (P_row) trên DEV

**Khoá protocol:** 2026-11-30, trước khi chạy. Script: [`experiments/e2_param_sweep.py`](../experiments/e2_param_sweep.py).
Đầu ra: `experiments/outputs/e2/` (không đưa lên Git). Cấu hình chốt: [`configs/default.yaml`](../configs/default.yaml) mục `proposed`.

## 1. Mục đích
TOPIC §10: khảo sát kích thước bộ lọc chiếu sáng, cửa sổ kết cấu và ngưỡng phân đoạn của P, mỗi tham số ≥ 3 giá trị,
kèm ảnh trung gian từng bước; chốt cấu hình P dùng cho E3 (ablation) và E4 (điểm gãy). **Chỉ dùng DEV, không chạm EVAL.**

## 2. Pipeline P đang xét (điểm xuất phát)
`texture_segment(illum="median", median_k=15, win=31, rel_thr=2.0, fixed_thr=0.05)`:
`g = ln I − median_k(ln I)` → `σ_W` (ô `win×win`, chỉ trên mặt đường) → `σ_W / m(y) > rel_thr` **VÀ** `σ_W > fixed_thr`
→ mở 7, đóng 7, bỏ vùng < 300 px (hậu xử lý chung với baseline, **không** khảo sát ở E2).

| Tham số | Vai trò theo lý thuyết (`docs/proposed_method_theory.md`) | Lưới |
|---|---|---|
| `median_k` (bộ lọc chiếu sáng) | Ước lượng `ln L` giữ viền. Chi tiết < k/2 ở lại trong `g` (kết cấu), cấu trúc > k/2 bị coi là chiếu sáng | 7, 15, 31, 61 |
| `win` (cửa sổ kết cấu) | Lớn hơn hạt đá, nhỏ hơn ổ gà nhỏ nhất (đường kính tương đương DEV: trung vị 51 px) | 15, 21, 31, 45, 61 |
| `rel_thr` (ngưỡng tương đối) | "Nhám gấp bao nhiêu lần đường lành cùng hàng" → **ở đâu** | 1.5, 2.0, 2.5, 3.0 |
| `fixed_thr` (ngưỡng tuyệt đối) | Đủ nhám tuyệt đối → **có hay không** (ảnh không ổ gà) | 0.03, 0.04, 0.05, 0.07 |

Thiết kế: một-tham-số-một-lần (OFAT) quanh điểm xuất phát cho `median_k`, `win`; lưới đầy đủ 4×4 cho hai ngưỡng
(vì hai vế AND tương tác). Tổng 23 cấu hình + mốc `empty`.

## 3. Dữ liệu
- **A (chọn tham số):** DEV, 393 ảnh có ổ gà + 200 ảnh không ổ gà (seed 0) — cùng tập với B2-T, P-N, A-1.
- **B (ràng buộc bóng):** 99 ảnh DEV có ổ gà (mỗi ảnh thứ 4, như S-1/A-1) × {không bóng, bóng soft k = 0.4, bóng sharp k = 0.4},
  cùng hàm sinh bóng và seed với S-1. Dùng để thấy vai trò của `median_k`/`win` với mép bóng — điều tập A (không bóng) không đo được.

## 4. Metric
- A: micro P / R / **F1** theo pixel (ảnh có ổ gà), sai số % hư hỏng trung bình, **% ảnh không ổ gà để trống**,
  % mặt đường tô nhầm trung bình trên ảnh không ổ gà.
- B: micro F1 từng điều kiện, độ giữ F1 = F1(bóng)/F1(không bóng), % mặt đường tô nhầm **trong bóng**.

## 5. Luật chốt (khoá trước khi chạy)
1. Chỉ tiêu chính: micro-F1 trên A.
2. Ràng buộc: độ giữ F1 bóng sharp ≥ (của điểm xuất phát) − 0.05; % ảnh sạch ≥ (của điểm xuất phát) − 2 điểm.
3. Chống khớp quá DEV: nếu cấu hình tốt nhất hơn điểm xuất phát < 0.005 F1 thì **giữ điểm xuất phát**.
4. Chọn từng tham số theo luật 1–3 (ngưỡng chọn chung trên lưới 4×4); ghép các giá trị đã chọn thành cấu hình cuối
   và chạy lại; nếu cấu hình ghép kém hơn thay đổi đơn lẻ tốt nhất thì lấy thay đổi đơn lẻ đó.

## 6. Dự đoán (từ lý thuyết, trước khi chạy)
1. **`median_k`:** k = 7 cho F1 thấp nhất trên A (k/2 ≈ 3 px nhỏ hơn kết cấu ổ gà → kết cấu ổ gà bị "trừ" vào chiếu sáng → recall giảm).
   F1 tăng đến 15–31 rồi bão hoà/giảm nhẹ. Với bóng sharp, k lớn **không** làm tô nhầm trong bóng giảm (median giữ bậc thang
   ở mọi k nhỏ hơn mảng bóng); góc cong của mép bóng bị cắt nhiều hơn khi k lớn → tô nhầm trong bóng tăng theo k.
2. **`win`:** F1 tốt nhất ở 31 (±1 nấc: 21–45). win = 15: σ_W nhiễu (ít mẫu) → nhiều đốm nhỏ, precision thấp.
   win = 61: ô gần bằng ổ gà điển hình → mờ biên, mất ổ gà nhỏ, recall giảm; dải σ_W cao quanh mép bóng rộng ≈ win/2
   → tô nhầm trong bóng sharp tăng theo win.
3. **`rel_thr`:** tăng rel_thr → precision tăng, recall giảm đơn điệu; F1 cực đại ở 2.0–2.5.
4. **`fixed_thr`:** tăng fixed_thr → % ảnh sạch tăng đơn điệu, recall giảm; ảnh hưởng tới F1 nhỏ hơn rel_thr
   (vì nền đường gần ≈ 0.052, xa ≈ 0.027 nên vế tuyệt đối chủ yếu cắt vùng xa/ảnh sạch).
5. Cấu hình chốt nằm trong ±1 nấc lưới quanh điểm xuất phát ở mọi tham số (điểm xuất phát đã được chọn có lý do trên DEV).

## 7. Cách chạy
```powershell
python experiments\e2_param_sweep.py                  # đầy đủ (A + B + hình), ghi experiments/outputs/e2/
python experiments\e2_param_sweep.py --quick          # chạy thử trên tập nhỏ
python experiments\e2_param_sweep.py --write-config   # thêm: ghi cấu hình chốt vào configs/default.yaml
```

---

# Kết quả (chạy 2026-11-30)

Đầu ra trong `experiments/outputs/e2/`: `summary.csv`, `tables.md`, `per_image_A.csv`, `per_image_B.csv`, `chosen_config.yaml`,
`fig_sweep.png`, `fig_thr_grid.png`, `fig_steps_<tham số>_<ảnh>.png` (ảnh `median`, `large`, `sharp_shadow`), `fig_pipeline_chosen.png`.
A = 393 ảnh có ổ gà + 200 ảnh không ổ gà (không bóng). B = 99 ảnh có ổ gà, bóng nhân tạo k = 0.4.

## Bảng theo từng tham số (các tham số khác = điểm xuất phát; **in đậm** = giá trị chốt)

| median_k | P | R | **F1 (A)** | % ảnh sạch | F1 soft | F1 sharp | Giữ sharp | % tô nhầm trong bóng sharp |
|---|---|---|---|---|---|---|---|---|
| 7 | .439 | .198 | .273 | 14.0 | .288 | **.243** | **.852** | **0.80** |
| **15** | .376 | .350 | .363 | 4.0 | **.323** | .174 | .492 | 3.15 |
| 31 | .326 | .451 | **.378** | 1.0 | .181 | .086 | .238 | 8.03 |
| 61 | .279 | **.498** | .357 | 0.0 | .081 | .053 | .159 | 12.87 |

| win | P | R | **F1 (A)** | % ảnh sạch | F1 soft | F1 sharp | Giữ sharp | % tô nhầm trong bóng sharp |
|---|---|---|---|---|---|---|---|---|
| 15 | **.384** | .326 | .353 | 2.5 | .322 | **.212** | **.615** | **2.23** |
| 21 | .368 | **.353** | .360 | 3.0 | .319 | .194 | .556 | 2.79 |
| **31** | .376 | .350 | **.363** | 4.0 | **.323** | .174 | .492 | 3.15 |
| 45 | .373 | .322 | .345 | 10.0 | .316 | .158 | .460 | 3.14 |
| 61 | .355 | .284 | .316 | **21.0** | .298 | .165 | .515 | 2.68 |

| rel_thr | P | R | **F1 (A)** | % ảnh sạch | F1 sharp | % tô nhầm trong bóng sharp |
|---|---|---|---|---|---|---|
| 1.5 | .276 | **.495** | .355 | 2.5 | .175 | 5.16 |
| **2.0** | .376 | .350 | **.363** | 4.0 | .174 | 3.15 |
| 2.5 | .448 | .238 | .311 | 10.5 | .156 | 2.02 |
| 3.0 | **.492** | .164 | .246 | **20.5** | .128 | **1.29** |

| fixed_thr | P | R | **F1 (A)** | % ảnh sạch | % tô nhầm (ảnh sạch) | F1 sharp |
|---|---|---|---|---|---|---|
| 0.03 | .329 | **.373** | .350 | 0.5 | 3.68 | .167 |
| 0.04 | .349 | .367 | .358 | 1.5 | 3.43 | .170 |
| **0.05** | .376 | .350 | **.363** | 4.0 | 3.06 | .174 |
| 0.07 | **.429** | .267 | .329 | **16.5** | **2.39** | .175 |

Lưới đầy đủ 4×4 (rel_thr × fixed_thr): xem `fig_thr_grid.png` / `tables.md`. F1 cao nhất của lưới là (2.0, 0.05) = .363;
ô kế tiếp (2.0, 0.04) = .358, (1.5, 0.05) = .355. Mốc `empty`: sai số % hư hỏng 3.54 (P chốt: 2.89).

## Áp luật chốt (§5)
- `median_k`: k = 31 có F1 cao hơn (.378, +0.015) nhưng **vi phạm cả hai ràng buộc**: độ giữ F1 sharp .238 < .492 − .05 và
  % ảnh sạch 1.0 < 4.0 − 2 → loại. k = 7, 61 có F1 thấp hơn → **giữ 15**.
- `win`: không giá trị nào hơn 31 → **giữ 31**.
- Ngưỡng: (2.0, 0.05) là ô F1 cao nhất của lưới → **giữ**.
- **Cấu hình chốt = điểm xuất phát:** `illum=median, median_k=15, win=31, rel_thr=2.0, fixed_thr=0.05`
  (P .376 / R .350 / F1 .363 trên A), đã ghi vào `configs/default.yaml` (mục `proposed`) để E3, E4 dùng.

## Đối chiếu dự đoán
1. **median_k** — k = 7 thấp nhất trên A: **ĐÚNG** (.273, recall .198). F1 tăng tới 15–31 rồi giảm nhẹ: **ĐÚNG** (đỉnh 31, 61 giảm còn .357).
   Tô nhầm trong bóng sharp tăng theo k: **ĐÚNG**, và mạnh hơn dự đoán (0.80 → 3.15 → 8.03 → 12.87%); bóng soft cũng tăng (0.50 → 9.56%).
2. **win** — F1 tốt nhất ở 31: **ĐÚNG** (21 gần bằng: .360). win = 61 mất recall: **ĐÚNG** (.284). win = 15 precision thấp: **SAI**
   (precision cao nhất .384, recall giảm). Tô nhầm trong bóng tăng đơn điệu theo win: **SAI** (2.23 → 3.15 ở 31–45 rồi giảm ở 61).
3. **rel_thr** — precision tăng, recall giảm đơn điệu; F1 cực đại ở 2.0–2.5: **ĐÚNG** (cực đại ở 2.0).
4. **fixed_thr** — % ảnh sạch tăng đơn điệu, recall giảm, ảnh hưởng F1 nhỏ hơn rel_thr: **ĐÚNG**
   (biên độ F1 .034 so với .117 của rel_thr).
5. Cấu hình chốt nằm trong ±1 nấc quanh điểm xuất phát: **ĐÚNG** (trùng điểm xuất phát).

## Nhận xét theo lý thuyết
- **median_k là tham số đánh đổi giữa kết cấu và bóng — hai mặt của cùng một thang kích thước.** Median cỡ k coi cấu trúc
  nhỏ hơn ≈ k/2 là "chi tiết" (giữ lại trong g) và cấu trúc lớn hơn là "chiếu sáng" (bị trừ đi).
  k nhỏ (7): kết cấu ổ gà (hạt bong tróc, gờ sâu — cỡ lớn hơn vài px) bị coi là chiếu sáng → g gần phẳng trong lòng ổ gà → recall tụt .198.
  k lớn (31–61): median **không bám được mép bóng cong** — median chỉ giữ bậc thang khi mép thẳng và dài hơn k; ở góc và
  khúc cong (bán kính < k/2) median cắt góc, phần dư g có một dải ≈ k/2 dọc mép → σ_W vọt thành dải (thấy rõ ở
  `fig_steps_median_k_sharp_shadow.png`: k = 61 tô gần hết viền bóng). Trên A không có bóng nên k lớn chỉ thêm recall (giữ cả
  độ dốc ở rìa ổ gà lớn); lợi F1 +.015 này không bù được mất độ giữ F1 khi có bóng (.49 → .24). Đây đúng là lý do luật chốt có
  ràng buộc bóng: **chọn tham số chỉ trên ảnh không bóng sẽ chọn sai hướng với mục tiêu của đề tài (thách thức C)**.
  k = 15 là điểm cân bằng; k = 7 là lựa chọn nếu ứng dụng ưu tiên ảnh bóng nặng (giữ F1 sharp .85, tô nhầm trong bóng 0.8%).
- **win:** đúng điều kiện "lớn hơn hạt đá, nhỏ hơn ổ gà nhỏ nhất". Đường kính tương đương ổ gà DEV trung vị 51 px:
  win = 61 vượt cỡ ổ gà điển hình → σ_W bị làm phẳng trên ổ gà nhỏ (lỗi ρ như B2) → recall và F1 giảm, đồng thời ảnh sạch tăng
  (21%) vì độ nhám nền cũng bị làm mượt. win = 15 ít mẫu nên σ_W dao động mạnh hơn, nhưng sau ngưỡng tương đối 2× và mở 7 px
  các đốm nhỏ bị xoá hết — vì thế precision không giảm như dự đoán; cái mất là recall (ổ gà không còn đủ "phủ" ô đo).
  Dải tô nhầm dọc mép bóng rộng ≈ win/2 về lý thuyết, nhưng ô lớn cũng pha loãng bậc thang với nhiều pixel phẳng hơn → σ_W
  tại mép thấp hơn và dễ rơi dưới ngưỡng 2× → hai hiệu ứng ngược chiều, nên tô nhầm trong bóng không đơn điệu (đỉnh ở 31–45).
- **rel_thr** trả lời "ở đâu": điều khiển gần như toàn bộ đánh đổi precision–recall (đường cong đơn điệu, biên độ F1 lớn nhất).
- **fixed_thr** trả lời "có hay không": gần như không đổi F1 dưới bóng (.167–.175) vì vế tuyệt đối chỉ cắt vùng nhám tuyệt đối thấp
  (đường xa, σ nền ≈ 0.027), không chạm vào dải mép bóng (σ cao). Tác dụng chính là % ảnh sạch (0.5 → 16.5%).
- **Vấn đề còn mở:** ở cấu hình chốt chỉ 4% ảnh không ổ gà để trống — vế tương đối gần như luôn tìm thấy "vùng nhám nhất hàng",
  và fixed_thr = 0.05 chưa đủ để chặn. Muốn ưu tiên ít báo động giả (ứng dụng ⑤–⑧) có thể dùng fixed_thr = 0.07
  (ảnh sạch 16.5%, F1 .329); không đổi cấu hình chốt vì luật lấy F1 làm chỉ tiêu chính. Con số 4% thấp hơn 5.5% ghi trong
  `proposed_method_theory.md` (P-N) — cần kiểm tra lại khác biệt blur/tập ảnh giữa hai lần chạy.

## Dùng cho E3, E4
Đọc mục `proposed` trong `configs/default.yaml`. E3 gỡ bước ② bằng `illum="log"` (giữ nguyên các tham số khác);
E4 dùng nguyên cấu hình này. Kết quả median_k cho dự đoán E4: điểm gãy với bóng sắc/cong sẽ đến sớm hơn bóng mềm.
