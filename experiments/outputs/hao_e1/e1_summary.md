# Tóm tắt kết quả Thí nghiệm E1 (Chứng cứ thách thức – Tập EVAL)

## 1. Bảng chỉ số theo tầng bóng — Toàn bộ 171 ảnh EVAL có ổ gà
| method | tier | n_images | micro_precision | micro_recall | micro_iou | micro_obj_recall | macro_damage_abs_err | micro_shadow_fp_road_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B0_otsu_global | tier_1 | 157 | 0.023 | 0.756 | 0.022 | 0.038 | 49.576 | 0.079 |
| B0_otsu_global | tier_2 | 10 | 0.001 | 0.012 | 0.001 | 0.000 | 17.390 | 12.522 |
| B0_otsu_global | tier_3 | 4 | 0.060 | 0.597 | 0.057 | 0.000 | 33.982 | 24.750 |
| B1_otsu_bimodal | tier_1 | 157 | 0.000 | 0.000 | 0.000 | 0.000 | 1.534 | 0.004 |
| B1_otsu_bimodal | tier_2 | 10 | 0.000 | 0.000 | 0.000 | 0.000 | 0.841 | 0.454 |
| B1_otsu_bimodal | tier_3 | 4 | NaN | 0.000 | 0.000 | 0.000 | 3.605 | 0.000 |
| B2_adaptive_local | tier_1 | 157 | 0.083 | 0.151 | 0.057 | 0.146 | 2.540 | 0.067 |
| B2_adaptive_local | tier_2 | 10 | 0.043 | 0.369 | 0.040 | 0.158 | 9.404 | 8.051 |
| B2_adaptive_local | tier_3 | 4 | 0.042 | 0.223 | 0.037 | 0.000 | 19.878 | 14.758 |
| B3_relative_median | tier_1 | 157 | 0.044 | 0.278 | 0.039 | 0.065 | 8.681 | 0.077 |
| B3_relative_median | tier_2 | 10 | 0.027 | 0.525 | 0.027 | 0.105 | 22.574 | 13.146 |
| B3_relative_median | tier_3 | 4 | 0.056 | 0.584 | 0.054 | 0.000 | 35.967 | 25.366 |

## 2. Bảng chỉ số theo tầng bóng — Tập con ổ gà tối rõ (`darkness <= 0.9`)
| method | tier | n_images | micro_precision | micro_recall | micro_iou | micro_obj_recall | macro_damage_abs_err | micro_shadow_fp_road_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B0_otsu_global | tier_1 | 59 | 0.029 | 0.937 | 0.029 | 0.035 | 43.405 | 0.062 |
| B0_otsu_global | tier_2 | 4 | 0.002 | 0.014 | 0.002 | 0.000 | 12.473 | 11.291 |
| B0_otsu_global | tier_3 | 4 | 0.060 | 0.597 | 0.057 | 0.000 | 33.982 | 24.750 |
| B1_otsu_bimodal | tier_1 | 59 | NaN | 0.000 | 0.000 | 0.000 | 1.362 | 0.000 |
| B1_otsu_bimodal | tier_2 | 4 | 0.000 | 0.000 | 0.000 | 0.000 | 1.617 | 1.145 |
| B1_otsu_bimodal | tier_3 | 4 | NaN | 0.000 | 0.000 | 0.000 | 3.605 | 0.000 |
| B2_adaptive_local | tier_1 | 59 | 0.125 | 0.261 | 0.092 | 0.227 | 2.206 | 0.056 |
| B2_adaptive_local | tier_2 | 4 | 0.105 | 0.399 | 0.091 | 0.400 | 7.434 | 7.096 |
| B2_adaptive_local | tier_3 | 4 | 0.042 | 0.223 | 0.037 | 0.000 | 19.878 | 14.758 |
| B3_relative_median | tier_1 | 59 | 0.074 | 0.607 | 0.070 | 0.135 | 9.882 | 0.061 |
| B3_relative_median | tier_2 | 4 | 0.074 | 0.601 | 0.071 | 0.200 | 18.590 | 11.585 |
| B3_relative_median | tier_3 | 4 | 0.056 | 0.584 | 0.054 | 0.000 | 35.967 | 25.366 |

## 3. Kiểm soát các yếu tố ngoài bóng giữa 3 tầng
| tier | n_images | mean_shadow_pct | n_overlap_pothole | median_road_area_px | median_gt_pct_of_road | median_pothole_darkness | pct_dark_potholes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tier_1 | 157 | 0.081 | 0 | 378102.000 | 0.468 | 0.936 | 37.580 |
| tier_2 | 10 | 13.723 | 0 | 395970.000 | 0.388 | 0.959 | 40.000 |
| tier_3 | 4 | 28.212 | 3 | 371387.000 | 0.243 | 0.772 | 100.000 |

## 4. 4 ca ngừng hoạt động tiêu biểu (xem `fig2_e1_failure_cases.png`)
| sample_id | tier | shadow_pct | overlaps | b0_precision | b0_iou | b0_dmg_err | b2_precision | b2_recall | b2_iou | b2_dmg_err |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 994528_RS_386_386RS191729_09405 | tier_2 | 21.280 | False | 0.000 | 0.000 | 16.906 | 0.072 | 0.271 | 0.060 | 11.466 |
| 1025856_RS_386_386RS169832_09020 | tier_2 | 18.940 | False | 0.000 | 0.000 | 19.586 | 0.008 | 0.235 | 0.007 | 16.971 |
| 1025741_RS_386_386RS169832_08445 | tier_3 | 27.890 | True | 0.004 | 0.004 | 35.887 | 0.001 | 0.154 | 0.001 | 27.380 |
| 994534_RS_386_386RS191729_09435 | tier_3 | 40.870 | True | 0.003 | 0.003 | 42.863 | 0.004 | 0.459 | 0.004 | 26.068 |

## 5. Đối chứng cô lập nguyên nhân C bằng bóng nhân tạo trên EVAL Tier 1
| method | k | n_images | micro_precision | micro_iou | macro_damage_abs_err | micro_shadow_fp_rate |
| --- | --- | --- | --- | --- | --- | --- |
| B0_otsu_global | 1.000 | 59 | 0.029 | 0.029 | 43.405 | 0.463 |
| B0_otsu_global | 0.800 | 59 | 0.026 | 0.025 | 41.965 | 0.894 |
| B0_otsu_global | 0.600 | 59 | 0.021 | 0.020 | 31.630 | 0.959 |
| B0_otsu_global | 0.400 | 59 | 0.016 | 0.016 | 29.214 | 0.972 |
| B2_adaptive_local | 1.000 | 59 | 0.125 | 0.092 | 2.206 | 0.026 |
| B2_adaptive_local | 0.800 | 59 | 0.031 | 0.029 | 10.418 | 0.338 |
| B2_adaptive_local | 0.600 | 59 | 0.023 | 0.022 | 17.718 | 0.581 |
| B2_adaptive_local | 0.400 | 59 | 0.021 | 0.020 | 20.235 | 0.665 |
| B3_relative_median | 1.000 | 59 | 0.074 | 0.070 | 9.882 | 0.102 |
| B3_relative_median | 0.800 | 59 | 0.030 | 0.030 | 23.553 | 0.694 |
| B3_relative_median | 0.600 | 59 | 0.022 | 0.022 | 31.569 | 0.961 |
| B3_relative_median | 0.400 | 59 | 0.021 | 0.021 | 32.819 | 0.983 |
