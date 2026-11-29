# R-4 — Kết quả (micro F1; `results/dev_summary.csv`, `results/real_summary.csv`)

| DEV tổng hợp, k=0.4 | B2 | P_row | P_row_MAD |
|---|---|---|---|
| không bóng | .172 | **.339** | .146 |
| soft | .069 | **.312** | .160 |
| sharp | .065 | **.180** | .154 |
| dapple | .077 | .099 | **.171** |

| Ảnh thật | B2 | P_row | P_row_MAD |
|---|---|---|---|
| EVAL tier 1 (157) | .107 | **.216** | .177 |
| EVAL tier 2 (10) | .078 | **.157** | .056 |
| EVAL tier 3 (4) | .071 | **.139** | .103 |
| extra tier 1 (42) | .170 | **.309** | .300 |
| extra tier 2 (3) | .093 | **.333** | .263 |
| extra tier 3 (5) | .127 | .529 | .529 |

Theo ảnh (221 ảnh thật): ΔF1 trung bình −0.061; MAD tốt hơn > .01 ở 75 ảnh, tệ hơn ở 126.

## Đối chiếu dự đoán
1. DEV dapple: MAD > P_row — **ĐÚNG** (.171 vs .099).
2. DEV không bóng/soft: MAD < P_row — **ĐÚNG**, và mất nhiều hơn dự kiến (.339 → .146).
3. Ảnh thật: MAD không hơn quá +.02 — **ĐÚNG**; thực tế MAD **kém hơn** ở mọi nhóm (trừ extra tier 3 hoà).

## Đọc
- Precision gần như giữ nguyên, **recall sụp** (DEV không bóng .318 → .092): MAD bỏ vành/vết nứt ổ gà (biến thiên thưa), đúng cơ chế R-2.
- Bóng tô nhầm (% mặt đường) MAD thấp hơn ở sharp/soft (3.0 → 0.39) nhưng là do tô ít hơn nói chung, không phải chọn lọc hơn.
- Lưu ý công bằng: ngưỡng rel 2.0 / fixed 0.05 được chọn cho σ_W. Một phần mất recall có thể do lệch ngưỡng,
  chưa tách được (muốn tách phải chỉnh ngưỡng MAD trên DEV — chưa làm).

## Kết luận
Không cải thiện. Giữ P_row với σ_W. R-1 → R-4 dùng làm phần phân tích điểm gãy (bóng lá) và
"vì sao thống kê bền không phải lời giải" trong báo cáo.
