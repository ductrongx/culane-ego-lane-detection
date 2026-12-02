# A-1 — Kết quả ablation P_row (E3)

`results/dev_mixed_summary.csv` (A), `results/synthetic_summary.csv` (B), `results/run_log.txt`.

## A — DEV không bóng (393 ảnh có ổ gà + 200 không)
| | P | R | F1 | Sai số % hư hỏng | % ảnh sạch |
|---|---|---|---|---|---|
| B2 | .194 | .170 | .181 | 3.22 | 9.0 |
| **P_row** | **.376** | .350 | **.363** | **2.89** | 5.5 |
| −median | .240 | .498 | .324 | 5.18 | 0.5 |
| −ln−median (bỏ I = R·L) | .228 | .478 | .309 | 5.36 | 0.5 |
| −abs | .319 | .374 | .344 | 3.41 | 0.0 |
| −row | .142 | .581 | .228 | 11.68 | 3.0 |
| −post | .364 | .355 | .359 | 2.94 | 2.5 |

## B — 99 ảnh DEV, bóng nhân tạo k = 0.4
| | F1 không bóng | F1 soft / sharp / dapple | Độ giữ F1 soft / sharp / dapple | % đường tô nhầm trong bóng soft / sharp / dapple |
|---|---|---|---|---|
| B2 | .172 | .069 / .065 / .077 | .40 / .38 / .45 | 21.1 / 21.5 / 36.6 |
| **P_row** | **.339** | **.312 / .180 / .099** | **.92 / .53** / .29 | **1.2 / 3.0** / 0.3 |
| −median | .311 | .052 / .053 / .009 | .17 / .17 / .03 | 13.9 / 13.5 / 0.0 |
| −ln−median | .291 | .012 / .010 / .005 | .04 / .03 / .02 | 11.8 / 12.0 / 0.1 |
| −abs | .323 | .291 / .171 / .099 | .90 / .53 / .31 | 1.5 / 3.3 / 0.3 |
| −row | .211 | .199 / .150 / .082 | .94 / .71 / .39 | 6.1 / 9.9 / 36.8 |
| −post | .336 | .309 / .177 / .098 | .92 / .53 / .29 | 1.3 / 3.1 / 0.5 |

## Đối chiếu dự đoán
1. −median: A chênh ≤ .03 — **SAI** (chênh .039); sharp tô nhầm trong bóng ≥ 2× (13.5 vs 3.0) và độ giữ thấp hơn (.17 vs .53) — **ĐÚNG**.
2. −abs: % ảnh sạch < 2% (0.0) và precision thấp hơn (.319 vs .376) — **ĐÚNG**.
3. −row: F1 A thấp hơn ≥ .03 (.228 vs .363) — **ĐÚNG**.
4. −post: precision và F1 thấp hơn — **ĐÚNG nhưng rất nhỏ** (.364/.359 vs .376/.363).
5. −ln−median: A chênh ≤ .03 — **SAI** (chênh .054).
6. −ln−median: tô nhầm trong bóng ≥ 2× (soft 10×, sharp 4×) và độ giữ thấp hơn (.04/.03 vs .92/.53) — **ĐÚNG**.
7. P_row giữ F1 tốt hơn B2 ở soft/sharp (.92/.53 vs .40/.38) — **ĐÚNG**; dapple cả hai < .5 (.29, .45) — **ĐÚNG**.

## Bước nào "chịu lực" cho thách thức nào
- **Bước ② (I = R·L: ln − median) là bước chịu lực chính cho BÓNG.** Bỏ nó, F1 dưới bóng sụp về ~.01 — **thấp hơn cả B2**
  (.065–.069). Toàn bộ lợi thế của P so với B2 khi có bóng đến từ bước này.
- Bước ② cũng giúp khi **không bóng** (F1 .309 → .363, precision .228 → .376), trái với dự đoán 5. Giả thuyết (chưa kiểm):
  trừ median còn xoá mép của mọi cấu trúc lớn (vạch sơn, mảng vá, thay đổi sáng tự nhiên), không chỉ mép bóng.
- **Chuẩn hoá theo hàng chịu lực cho PHỐI CẢNH** (bỏ: F1 .363 → .228, sai số hư hỏng ×4).
- Vế tuyệt đối σ_W > 0.05 và hậu xử lý đóng góp nhỏ (−.019 và −.004 F1).
- Điểm gãy bóng lá còn nguyên: không biến thể nào giữ được F1 ở dapple (khớp R-1, R-2).

---

# A-3 — Median thắng đồng hình vì median, hay vì γ / thang σ?

`results/ssr_gauss_dev_mixed_summary.csv`, `results/ssr_gauss_synthetic_summary.csv`, `results/ssr_gauss_log.txt`.

| | P (A) | F1 (A) | Độ giữ F1 soft / sharp / dapple | Tô nhầm trong bóng soft / sharp |
|---|---|---|---|---|
| homo (γ 0.5/1.5, σ 30) | .242 | .329 | .18 / .16 / .03 | 12.9 / 12.7 |
| G-30 (γ 0/1, σ 30) | .260 | .343 | .16 / .13 / .03 | 11.7 / 12.0 |
| G-4 (γ 0/1, σ 4.3) | .295 | .329 | .56 / .15 / .17 | 2.6 / 11.1 |
| **P_row (median 15)** | **.376** | **.363** | **.92 / .53 / .29** | **1.2 / 3.0** |

## Đối chiếu dự đoán
8. G-30 tốt hơn homo dưới bóng sharp — **SAI** (độ giữ .13 < .16; tô nhầm 12.0 vs 12.7, gần như bằng). γ_L = 0.5 KHÔNG
   phải lý do đồng hình thua.
9. G-30 precision > .242 — **ĐÚNG nhưng nhỏ** (.260).
10. G-4 thua P_row dưới bóng sharp — **ĐÚNG, rất rõ** (độ giữ .15 vs .53; tô nhầm 11.1% vs 3.0%).
11. G-4 tốt hơn G-30 dưới bóng sharp — **ĐÚNG về dấu nhưng rất nhỏ** (.15 vs .13). Ở bóng soft thì khác hẳn
    (.56 vs .16; tô nhầm 2.6 vs 11.7).

## Kết luận
- **Gauss → median là yếu tố quyết định ở mép bóng sắc.** Dù đúng thang (σ 4.3) và bỏ γ, Gauss vẫn tô nhầm ~11% đường
  trong bóng sharp; median 3%. Gauss làm nhoè bậc thang thành dải dư (halo) → σ_W vọt ở mép; median giữ bậc thang.
- **Thang σ quan trọng với bóng mềm**: mép mềm vốn đã thoải, Gauss nhỏ bám theo được (G-4 soft gần P_row về tô nhầm),
  Gauss lớn thì không. Nhưng vẫn kém median (độ giữ .56 vs .92).
- γ gần như không đóng góp. Giả thuyết "đồng hình thua vì γ_L = 0.5" bị bác.

---

# A-4 — Ước lượng m(y): nội suy hàng thiếu và làm trơn

`results/m_estimate_dev_mixed_summary.csv`, `results/m_estimate_synthetic_summary.csv`, `results/m_estimate_log.txt`.

% pixel mặt đường nằm trong hàng có < 20 pixel đường (tập A): **0.000%**.

| | P (A) | R (A) | F1 (A) | F1 none / soft / sharp / dapple (B) | Tô nhầm trong bóng sharp |
|---|---|---|---|---|---|
| **P_row** | .3761 | .3502 | **.3627** | .3387 / .3120 / .1799 / .0991 | 3.00 |
| −interp | .3759 | .3503 | .3627 | .3388 / .3120 / .1799 / .0991 | 3.00 |
| −smooth | .3763 | .3477 | .3614 | .3373 / .3099 / .1793 / .0983 | 2.97 |

## Đối chiếu dự đoán
12. % pixel đường trong hàng thưa < 1% — **ĐÚNG** (0.000%: mặt nạ làn không có hàng 1–19 pixel; hàng NaN là hàng **không có** pixel đường, phía trên/dưới làn).
13. −interp: |ΔF1| ≤ 0.005 — **ĐÚNG** (|ΔF1| ≤ 0.0001 ở A và cả 4 điều kiện B).
14. −smooth: F1 A thấp hơn ≥ 0.01 — **SAI** (chỉ −0.0013; recall −.0025, precision +.0002).

## Kết luận
- **Nội suy không chịu lực.** Nó chỉ điền giá trị cho các hàng nằm ngoài làn; khác biệt nhỏ còn lại đến từ việc làm trơn Gauss
  "kéo" các giá trị điền đó vào vài hàng đầu làn.
- **Làm trơn đóng góp rất nhỏ** (+.001 F1, chủ yếu recall). Giả thuyết "ổ gà lớn kéo trung vị hàng của chính nó lên" có xảy ra
  nhưng hiếm/ nhẹ trên DEV.
- Vì vậy luật lý tưởng $m(y) = \text{median}_{x'}\,\sigma_W(x', y)$ trong lý thuyết mô tả **trung thực** P_row: hai chi tiết cài
  đặt không làm thay đổi kết quả đáng kể. Phần chịu lực của bước ④ là **gom theo hàng** (A-1: bỏ → F1 .228).
