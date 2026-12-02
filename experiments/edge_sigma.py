# import numpy as np, cv2
# from pothole_shadow.proposed import local_std
#
# for k in [0.8, 0.4]:
#     for edge_sigma in [0, 4, 16, 48]:
#         row = np.full((1, 400), 150.0, np.float32)               # mặt đường sáng 150
#         mask = np.zeros_like(row); mask[:, 200:] = 1              # nửa phải là bóng
#         if edge_sigma > 0:
#             mask = cv2.GaussianBlur(mask, (0, 0), edge_sigma)     # làm mờ viền
#         img = row * (1 - (1 - k) * mask)                          # I' = I·k trong bóng
#         sw = local_std(np.log(img + 1), np.ones_like(row, bool), 31)
#         print(f"k={k} edge_sigma={edge_sigma:2d} → σ_W lớn nhất tại viền = {sw.max():.3f}")


# import numpy as np
# road  = np.array([120,122,121,121,120,122,122,121,120], float)
# pot   = np.array([ 80,150, 95,140, 60,130, 70,145, 90], float)
# for name, x in [("lành", road), ("ổ gà", pot), ("ổ gà trong bóng k=0.4", pot*0.4)]:
#   print(f"{name:22s} σ trên I = {x.std():5.1f}   σ trên ln I = {np.log(x).std():.3f}")


from pothole_shadow.evaluation.metrics import pixel_metrics
from pothole_shadow.proposed import texture_segment
import cv2
from pothole_shadow import RoadDataset

s = RoadDataset(split="dev", only_potholes=True, metadata_path="../data/metadata_full.csv")[0]
pred = texture_segment(cv2.cvtColor(s.image_bgr, cv2.COLOR_BGR2RGB), s.lane_mask, illum="log", win=31)
print(pixel_metrics(pred, s.pothole_mask, s.lane_mask))   # in TP, FP, FN, precision, recall, F1, IoU

