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
