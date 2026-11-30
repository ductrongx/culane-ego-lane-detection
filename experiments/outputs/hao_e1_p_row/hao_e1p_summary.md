# Tóm tắt E1 cho P_row (so với B2) – tập EVAL

## 1. Chỉ số theo tầng bóng — toàn bộ 171 ảnh EVAL có ổ gà
| method | tier | n_images | micro_precision | micro_recall | micro_f1 | micro_iou | micro_obj_recall | macro_damage_abs_err | micro_shadow_fp_road_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B2_adaptive_local | tier_1 | 157 | 0.083 | 0.151 | 0.107 | 0.057 | 0.146 | 2.540 | 0.067 |
| B2_adaptive_local | tier_2 | 10 | 0.043 | 0.369 | 0.078 | 0.040 | 0.158 | 9.404 | 8.051 |
| B2_adaptive_local | tier_3 | 4 | 0.042 | 0.223 | 0.071 | 0.037 | 0.000 | 19.878 | 14.758 |
| P_row | tier_1 | 157 | 0.139 | 0.490 | 0.216 | 0.121 | 0.102 | 4.679 | 0.022 |
| P_row | tier_2 | 10 | 0.096 | 0.436 | 0.157 | 0.085 | 0.000 | 4.448 | 1.828 |
| P_row | tier_3 | 4 | 0.089 | 0.325 | 0.139 | 0.075 | 0.000 | 10.116 | 5.587 |

## 2. Chỉ số theo tầng bóng — tập con ổ gà tối rõ (`darkness <= 0.9`)
| method | tier | n_images | micro_precision | micro_recall | micro_f1 | micro_iou | micro_obj_recall | macro_damage_abs_err | micro_shadow_fp_road_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B2_adaptive_local | tier_1 | 59 | 0.125 | 0.261 | 0.169 | 0.092 | 0.227 | 2.206 | 0.056 |
| B2_adaptive_local | tier_2 | 4 | 0.105 | 0.399 | 0.167 | 0.091 | 0.400 | 7.434 | 7.096 |
| B2_adaptive_local | tier_3 | 4 | 0.042 | 0.223 | 0.071 | 0.037 | 0.000 | 19.878 | 14.758 |
| P_row | tier_1 | 59 | 0.129 | 0.683 | 0.217 | 0.122 | 0.099 | 6.179 | 0.012 |
| P_row | tier_2 | 4 | 0.167 | 0.343 | 0.225 | 0.127 | 0.000 | 2.865 | 1.550 |
| P_row | tier_3 | 4 | 0.089 | 0.325 | 0.139 | 0.075 | 0.000 | 10.116 | 5.587 |

## 3. Yếu tố ngoài bóng giữa 3 tầng
| tier | n_images | mean_shadow_pct | n_overlap_pothole | median_road_area_px | median_gt_pct_of_road | median_pothole_darkness | pct_dark_potholes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| tier_1 | 157 | 0.081 | 0 | 378102.000 | 0.468 | 0.936 | 37.580 |
| tier_2 | 10 | 13.723 | 0 | 395970.000 | 0.388 | 0.959 | 40.000 |
| tier_3 | 4 | 28.212 | 3 | 371387.000 | 0.243 | 0.772 | 100.000 |

## 4. 4 ca thất bại của B2 (xem `fig2_hao_e1p_failure_cases.png`)
| sample_id | tier | shadow_pct | b2_precision | b2_recall | b2_iou | b2_dmg_err | prow_precision | prow_recall | prow_iou | prow_dmg_err |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 994528_RS_386_386RS191729_09405 | tier_2 | 21.280 | 0.072 | 0.271 | 0.060 | 11.466 | 0.164 | 0.197 | 0.098 | 0.841 |
| 1025856_RS_386_386RS169832_09020 | tier_2 | 18.940 | 0.008 | 0.235 | 0.007 | 16.971 | 0.056 | 0.936 | 0.056 | 8.825 |
| 1025741_RS_386_386RS169832_08445 | tier_3 | 27.890 | 0.001 | 0.154 | 0.001 | 27.380 | 0.016 | 1.000 | 0.016 | 15.096 |
| 994534_RS_386_386RS191729_09435 | tier_3 | 40.870 | 0.004 | 0.459 | 0.004 | 26.068 | 0.026 | 1.000 | 0.026 | 9.100 |

## 5. Bóng nhân tạo trên EVAL tier_1
| method | k | n_images | micro_precision | micro_iou | macro_damage_abs_err | micro_shadow_fp_rate |
| --- | --- | --- | --- | --- | --- | --- |
| B2_adaptive_local | 1.000 | 59 | 0.125 | 0.092 | 2.206 | 0.026 |
| B2_adaptive_local | 0.800 | 59 | 0.031 | 0.029 | 10.418 | 0.338 |
| B2_adaptive_local | 0.600 | 59 | 0.023 | 0.022 | 17.718 | 0.581 |
| B2_adaptive_local | 0.400 | 59 | 0.021 | 0.020 | 20.235 | 0.665 |
| P_row | 1.000 | 59 | 0.129 | 0.122 | 6.179 | 0.063 |
| P_row | 0.800 | 59 | 0.130 | 0.122 | 6.146 | 0.063 |
| P_row | 0.600 | 59 | 0.131 | 0.123 | 6.094 | 0.062 |
| P_row | 0.400 | 59 | 0.128 | 0.120 | 6.209 | 0.066 |
