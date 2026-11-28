# Ghi chú nghiên cứu: Phương pháp P dưới bóng đổ

> **Nhánh:** `research/autoresearch` · **Ngày:** 2026-11-28 · **Trạng thái:** đã thử 12 bước trên tập DEV (+ 8 ảnh extra). **Chưa chạy trên tập EVAL.**
>
> Mỗi bước đều ghi **dự đoán trước khi chạy** (commit `research(protocol): …`) rồi mới ghi kết quả (commit `research(results): …`). Chi tiết từng bước: `experiments/<tên bước>/protocol.md` và `analysis.md`.

---

## 0. Tóm tắt trong 5 dòng

1. **Lấy log thật sự giữ được ổ gà bên trong bóng.** Khi dùng ngưỡng cố định, recall không giảm khi có bóng.
2. **Bóng làm hỏng phương pháp chỉ qua VIỀN bóng.** Viền là một bước nhảy sáng/tối, nên σ_W tăng vọt và bị tô nhầm thành ổ gà. Độ tối bên trong bóng không gây hại.
3. **Thay lọc Gauss bằng lọc median** (bộ lọc giữ được viền) thì gỡ được gần hết lỗi ở viền. Phần còn lại không xử lý được là **bóng lá lốm đốm**, đúng như điểm gãy đã dự đoán.
4. **Otsu làm sai lệch kết quả.** Viền bóng kéo ngưỡng Otsu lên hoặc xuống. Hai kết luận rút ra ban đầu là ảo giác do Otsu (xem §4). Vì vậy phải dùng ngưỡng cố định chọn trên tập dev.
5. **Trần hiện tại:** trên ảnh DNIT, F1 khoảng **0.24–0.25**. Thứ duy nhất phân biệt được ổ gà là độ nhám. Ổ gà **không** tối hơn, cũng **không** có hình dạng khác so với vùng tô nhầm.

---

## 1. Cấu hình tốt nhất hiện tại

```
Ảnh → xám, Gauss 3×3 → ② ln I − median₁₅(ln I) → ③ σ_W (cửa sổ 31) →
      ④ (σ_W / trung vị σ_W cùng hàng > 2)  VÀ  (σ_W > 0.05) → ⑤ mở 7 · đóng 7 · bỏ vùng < 300 px
```

```python
from pothole_shadow.proposed import texture_segment
mask = texture_segment(image_rgb, lane_mask, illum="median", median_k=15, win=31,
                       rel_thr=2.0, fixed_thr=0.05)          # bool (H, W), True = ổ gà
```

| Bước | Thay đổi so với lý thuyết gốc (`docs/proposed_method_theory.md`) | Lý do |
|---|---|---|
| ② | Ước lượng ánh sáng bằng **median** thay cho Gauss (homomorphic) | Gauss làm nhoè viền bóng, nên viền bị tô nhầm. Median giữ được bậc thang của viền |
| ④ | **Ngưỡng kép** (tương đối theo hàng VÀ tuyệt đối) thay cho Otsu | Otsu luôn chia ảnh làm đôi và nhảy ngưỡng theo viền bóng. Ngưỡng tương đối tự thích nghi với khoảng cách và loại mặt đường. Ngưỡng tuyệt đối chặn trường hợp "luôn tìm thấy gì đó" |

| Tập đánh giá | F1 pixel |
|---|---|
| Dev trộn (có + không ổ gà), không bóng | **0.241** |
| Dev có ổ gà + bóng giả (k = 0.4, viền mềm 4 px) | **0.312** |
| Extra, 8 ảnh có bóng thật | **0.494** (micro). Lưu ý: 4/8 ảnh mất hẳn ổ gà, xem §3 |

Mã nguồn: `src/pothole_shadow/proposed/texture_seg.py` (P), `region_filter.py` (đặc trưng vùng). Test nằm trong `tests/`, toàn bộ 38 test đều qua.

---

## 2. Cách đánh giá (đọc trước khi so số)

- **Không động vào EVAL.** Mọi bước đều chạy trên DEV để giữ EVAL sạch cho lần chấm cuối (E1–E4).
- **TUNE / TEST:** dev được chia theo chỉ số ảnh. Tham số được chọn trên TUNE và chấm trên TEST, nên không có chuyện chọn và chấm trên cùng ảnh. Có hai loại tập TEST:
  - *Chỉ ảnh có ổ gà* (99 ảnh): dùng cho các thí nghiệm bóng.
  - *Trộn* (99 có + 99 không ổ gà): gần thực tế hơn, vì phần lớn ảnh khảo sát không có ổ gà.
  - ⚠️ **Số của hai loại tập không so trực tiếp với nhau được.** Precision trên tập trộn thấp hơn khoảng một nửa.
- **Bóng giả:** `apply_shadow` làm `I' = I · k` trong vùng bóng. Vùng bóng là các mảng tán cây ngẫu nhiên hợp với vùng ổ gà nới rộng 20 px, nên bóng chắc chắn đè lên ổ gà. Độ mềm viền chỉnh bằng `edge_sigma`. Bóng lá giả: đốm nhỏ (`blob_sigma=8`), viền 1 px.
- **Metric:** micro-F1 / precision / recall mức pixel trong `lane_mask` (xem `docs/METRICS.md`). Thêm "% vùng bóng bị tô nhầm" và "% ảnh không ổ gà sạch hoàn toàn".
- **Metadata:** dùng `data/metadata_full.csv` (= `data/metadata.csv` của `main` lúc bắt đầu, có đủ 50 mẫu extra). File `data/metadata.csv` trong working tree lúc chạy thí nghiệm bị thiếu 50 mẫu này (có thể do chạy lại bước 3 mà chưa chạy lại bước 4 của README — chưa xác minh).

---

## 3. Hành trình 12 bước

| # | Bước | Câu hỏi | Kết quả chính | Dự đoán |
|---|---|---|---|---|
| 0 | Viết P | P có hơn baseline khi không bóng? | P_log F1 .208 vs B2 .172 (Otsu, chỉ ảnh có ổ gà) | — |
| 1 | `p_ablation` (E3+E4) | log/homomorphic có giữ F1 dưới bóng? | F1 .208 → .078 (k=.6) → .040 (k=.4). Homomorphic ≈ log | ❌ |
| 2 | `p_edge_mechanism` | Hỏng vì tối hay vì viền? | **Tối đều cả ảnh: .193. Viền sắc: .027.** Viền càng mềm thì càng hồi phục | ✅ |
| 3 | `p_small_sigma_hp` | High-pass Gauss σ nhỏ có triệt được viền? | Có, nhưng mất điểm khi không bóng (σ=2: .134 / .130). Phải đánh đổi | ½ |
| 4 | `hough_lines` | Loại vạch sơn bằng Hough? | F1 gần như không đổi (.208 → .207). Loại vạch thì lỗi dời sang chỗ khác | ❌ |
| 5 | `otsu_forced_split` | Otsu bị ép chia làm precision thấp? | Ngưỡng cố định σ_W > .09: F1 .208 → **.271**. Nhưng 93% ảnh không ổ gà vẫn bị tô | ½ |
| — | Gallery 787 ảnh không ổ gà | Cái gì bị tô nhầm? | (1) mặt nhựa nhám, nhất là gần camera; (2) bóng lá; (3) vệt bánh xe; (4) dải mỏng dọc mép đường | quan sát |
| 6 | `row_relative` | Chia σ_W theo trung vị hàng (khử hiệu ứng gần/xa)? | F1 ảnh có ổ gà **.303**, nhưng 0% ảnh không ổ gà sạch, vì ngưỡng tương đối "luôn tìm thấy gì đó" | ½ |
| 7 | `median_retinex` | Median thay Gauss? | med31: .182 / .191 (viền mềm), vượt mọi điểm Gauss. Bóng lá vẫn hỏng | ½ |
| — | Chẩn đoán | Vì sao viền sắc vẫn hỏng, vì sao có "điểm lạ"? | **Otsu đổi ngưỡng theo viền bóng.** Median hỏng ở viền cong và đốm nhỏ hơn k/2 | — |
| 8 | `illum_fixed_thr` | So lại bước ② bằng ngưỡng cố định | **med15: .265 / .262 / .175** (không bóng / viền mềm / viền sắc). Recall không đổi dưới bóng | ✅ 4/4 |
| 9 | `real_shadow_extra` | Có đúng trên bóng thật? | Đúng hướng (med15 .264 > log .179), nhưng ảnh extra là đường đất chụp cận nên **lệch miền** | ½ |
| 10 | `dual_threshold` | Ngưỡng tương đối VÀ tuyệt đối? | Dev trộn **.241**, extra **.494**. Nhưng 4/8 ảnh extra mất ổ gà nhỏ, chỉ 4% ảnh sạch | ½ |
| 11 | `region_filter` | Lọc theo đặc trưng từng vùng? | Hình dạng và độ tối **không** phân biệt được. Chỉ +.009 | ❌ |

(✅ đúng · ❌ sai · ½ đúng một phần)

---

## 4. Các phát hiện chính, có chứng cứ

### 4.1. Bóng làm hỏng qua VIỀN, không qua độ tối

![viền bóng](../to_human/figs/h11_edge.png)

- Cùng 99 ảnh, cùng độ đậm k = 0.4, chỉ đổi độ sắc của viền thì F1 tăng dần đều từ .027 lên .148. Làm tối đều cả mặt đường (không có viền) thì F1 là .193.
- **Tính toán:** trong miền log, viền là một bước nhảy cao ln(1/k). Cửa sổ nằm vắt ngang viền có σ_W ≈ ln(1/k)/2. Ở k = 0.4 giá trị này là 0.46, **gấp 4.5 lần độ nhám của ổ gà** (đo được khoảng 0.10; mặt đường lành khoảng 0.04).

![ví dụ σ_W](../to_human/figs/example_sigma_w.png)

### 4.2. Median gỡ được viền; Gauss buộc phải đánh đổi

![đánh đổi](../to_human/figs/hm1_tradeoff.png)

Với ngưỡng cố định (bước 8), F1 như sau:

| Bước ② | Không bóng | Viền mềm | Viền sắc | Bóng lá |
|---|---|---|---|---|
| log | .271 | .085 | .087 | .079 |
| Gauss high-pass σ=2 | .225 | .223 | .056 | .091 |
| **median k=15** | .265 | **.262** | **.175** | .090 |
| median k=31 | **.290** | .195 | .111 | .080 |

Median giữ nguyên bậc thang của viền, nên phần dư tại viền gần bằng 0. Hạt đá trong ổ gà nhỏ hơn k/2 nên vẫn nằm lại trong phần dư.

### 4.3. Otsu làm sai lệch kết luận

![chẩn đoán](../to_human/figs/hm1_edge0_cases.png)

- Viền bóng làm ngưỡng Otsu hiệu dụng tăng (med31: .059 không bóng → .109 viền sắc). Ngưỡng .109 **cao hơn độ nhám của ổ gà**, nên ổ gà bị bỏ sót.
- **Kết luận cũ cần bỏ:**
  - "Ổ gà trong bóng bị bỏ sót vì log không đủ" (bước 1). Thực ra là do Otsu: với ngưỡng cố định, recall gần như không đổi (.404 → .424).
  - "median k=15 tốt hơn khi có bóng viền sắc" (bước 7). Đây là ảo giác: bóng vô tình kéo một ngưỡng Otsu vốn đã quá thấp lên cao hơn.
- ⚠️ `to_human/report_2026-11-28.html` được viết **trước** khi phát hiện điều này, nên vẫn còn các kết luận dựa trên Otsu.

### 4.4. Hai câu hỏi cần hai loại ngưỡng

| Ngưỡng | Trả lời câu hỏi | Điểm yếu |
|---|---|---|
| Tuyệt đối (σ_W > t) | "Ảnh này có gì bất thường không?" | Không chuyển được sang camera hay mặt đường khác |
| Tương đối (σ_W / trung vị hàng > r) | "Bất thường nằm ở đâu?" | Luôn tìm thấy gì đó |

Ngưỡng kép (AND) kết hợp cả hai. Trên bóng thật, gần như toàn bộ vùng tô nhầm biến mất:

![ngưỡng kép trên extra](../to_human/figs/hd1_extra_dual.png)

### 4.5. Trần của đặc trưng σ_W

Trung vị đặc trưng của 140 vùng ổ gà so với 1755 vùng tô nhầm (bước 11):

| | nhám / vành | độ tối / vành | solidity | độ thuôn | diện tích % |
|---|---|---|---|---|---|
| tô nhầm | 1.47 | −0.014 | 0.98 | 1.63 | 0.28 |
| ổ gà | **1.77** | +0.002 | 0.96 | 1.67 | **0.58** |

→ Ổ gà DNIT **không tối hơn** xung quanh. Đây là lần thứ ba giả định "ổ gà tối" bị bác bỏ, sau E1 và TOPIC §11. Ổ gà cũng **không khác về hình dạng**. Muốn vượt trần khoảng 0.25 cần một **loại đặc trưng khác hẳn**.

---

## 5. Giới hạn và rủi ro (bắt buộc ghi trong báo cáo)

- **Hầu hết kết quả về bóng là bóng giả.** Bóng giả nhân cả nhiễu cảm biến với k, nên **không tái hiện được** điểm gãy "bóng quá tối, nhiễu lấn át".
- **Mỗi cấu hình chạy một lần với một seed.** Chưa có khoảng tin cậy.
- **Tập dev chưa gán nhãn bóng.** "tier_1" ở dev chỉ là giá trị mặc định. Gallery cho thấy dev có ảnh bóng lá thật, nên số "không bóng" thực chất là "chưa biết".
- **Extra chỉ có 12/50 ảnh có mặt nạ bóng** trên máy. Mặt nạ hiện có cũng thiếu (ví dụ TSU33 nhiều bóng cây nhưng chỉ vẽ một góc). Ảnh extra là đường đất chụp cận, **ngoài phạm vi** TOPIC §4.
- **F1 trên extra có ý nghĩa thống kê rất thấp** (8 ảnh). Con số micro .494 che việc 4/8 ảnh mất hẳn ổ gà.
- **w = 31 và k = 15 tính theo pixel**, chưa điều chỉnh theo độ phân giải ảnh.
- Retinex bằng bộ lọc giữ viền (median, bilateral) **đã có trong tài liệu**. Chưa tra cứu để trích dẫn đúng.

---

## 6. Việc cần làm tiếp

| Ưu tiên | Việc | Ghi chú |
|---|---|---|
| **1** | **Khoá cấu hình §1, chạy E1–E4 chính thức trên EVAL** (10 ảnh tier_2, 4 ảnh tier_3, cùng camera DNIT) | Phần bắt buộc của đồ án. Sau bước này không chỉnh phương pháp nữa |
| 2 | Push 38 mặt nạ bóng còn thiếu của extra (nếu có), và gán nhãn bóng cho khoảng 30–50 ảnh dev | Dùng `tools/shadow_annotator`. Có thể lọc ứng viên bằng `estimate_shadow_mask` |
| 3 | Bóng lá: dùng sắc độ (log-chromaticity, Finlayson 2006 / Maxwell 2019 trong `docs/hao.md`) | Median không xử lý được đốm nhỏ hơn k/2 |
| 4 | Bóng quá tối: tăng ε trong ln(I + ε), thêm nhiễu vào bóng giả | Kiểm chứng điểm gãy #3 của TOPIC §9.3 |
| 5 | Đặc trưng mới để vượt trần σ_W (Gabor / LBP, hướng biên) | Mở, tốn thời gian |
| — | Tra cứu tài liệu median-retinex để trích dẫn | Trước khi viết báo cáo |

---

## 7. Xem lại kết quả bằng mắt

```bash
# Trang xem mọi ảnh (xanh lá = tô đúng, đỏ = tô nhầm, xanh dương = bỏ sót), ảnh tệ nhất ở đầu trang
.venv/bin/python to_human/make_gallery.py --split dev
.venv/bin/python to_human/make_gallery.py --split dev --no-potholes --fixed-thr 0.09   # chỉ ảnh không ổ gà
.venv/bin/python to_human/make_gallery.py --split extra                                 # bóng thật
# → mở to_human/gallery/<tên>/index.html (thư mục này không commit)
```

Chạy lại một thí nghiệm: `.venv/bin/python experiments/<bước>/code/<script>.py` (mỗi script mất khoảng 2–5 phút trên CPU).
