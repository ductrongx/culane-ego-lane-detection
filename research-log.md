# Research log
- 2026-11-28 — Bootstrap từ plan có sẵn (docs/TOPIC.md, docs/proposed_method_theory.md). Tạo nhánh research/autoresearch, viết P (src/pothole_shadow/proposed/texture_seg.py).
- 2026-11-28 — H1 (E3+E4 tổng hợp): log giúp một phần, dự đoán "phẳng tới k=.3" bị bác bỏ.
- 2026-11-28 — H1.1: xác nhận mép bóng là cơ chế gãy. Hướng: DEEPEN → H2 triệt mép bóng.
- 2026-11-28 — H2: σ nhỏ = bền với bóng nhưng mất chính xác khi không bóng. Báo cáo to_human/report_2026-11-28.html. Tiếp: H3.
- 2026-11-28 — H-L1 (ý của người dùng): loại vạch Hough — F1 không đổi; với P, Otsu dời ngưỡng nên FP chỉ dời chỗ.
- 2026-11-28 — H-O1: ngưỡng cố định σ_W>0.09 (chọn trên tune) tăng precision .136→.204, F1 .208→.271; η gate yếu; 93% ảnh không ổ gà vẫn bị tô → giới hạn ở đặc trưng σ_W.
- 2026-11-28 — H-R1: độ nhám tương đối theo hàng: F1 (ảnh có ổ gà) .303 tốt nhất; nhưng 0% ảnh không ổ gà sạch — ngưỡng tương đối luôn tìm thấy gì đó.
- 2026-11-28 — H-M1: median retinex k=31: không bóng .182, bóng mép 4px .191 (vượt mọi Gauss high-pass); mép sắc còn gãy với k=31; bóng lá chưa giải quyết.
- 2026-11-28 — H-M1 chẩn đoán: median hỏng ở viền sắc cong/đốm < k/2; điểm lạ med15 là do Otsu đổi ngưỡng. Bài học: so bước ② với ngưỡng cố định.
- 2026-11-28 — H-M2: ngưỡng cố định thay Otsu. 4/4 dự đoán đúng. med15: .265/.262/.175; recall không đổi dưới bóng → H1 'bỏ sót' là do Otsu.
- 2026-11-28 — H-X1 bóng thật extra: med15 & hp2 > log về hướng; nhưng lệch miền (đường đất, cận cảnh) + mặt nạ bóng thiếu → không có số sạch.
- 2026-11-28 — H-D1 ngưỡng kép (r>2 & σ_W>.05, median15): dev trộn F1 .241 (tốt nhất), extra .264→.494; nhưng 4/8 ảnh extra mất ổ gà nhỏ; ảnh sạch chỉ 4%.
- 2026-11-28 — H-V1 lọc vùng: âm tính phần lớn. Ổ gà không tối hơn/không đặc hơn vùng sai; chỉ độ nhám-so-với-vành tách được. DNIT F1 .250 (+.009). Trần σ_W ≈ .25.

## 2026-11-28 — H-G1: tham số homomorphic đúng như proposed_method_theory.md
- Tài liệu của người khác (docs/proposed_method_theory.md) đã được cài hết trong 12 bước. Chỉ còn bộ tham số (σ≈3.3, γL=.5, γH=1.5) là chưa đo.
- Kết quả: γL=.5 làm F1 dưới viền mềm rơi từ .241 xuống .084 (37% vùng bóng bị tô). Đặt γL=0 sẽ sửa được. med15 vẫn tốt nhất.

## 2026-11-28 — O-1: so sánh tổng thể ban đầu vs tối ưu (lần đầu chạy toàn bộ EVAL)
- EVAL tier 1: B2 .107 · P gốc .106 · P tối ưu .216. EVAL trộn: .035 / .014 / .054. Dev trộn: .138 / .086 / .241.
- P gốc theo tài liệu thua baseline độ tối khi không bóng. P tối ưu thắng ở mọi tập. Nút thắt còn lại: FP trên ảnh không ổ gà (chỉ 4.6% sạch).
