import cv2
import numpy as np

img = cv2.imread("paper12.png")
if img is None:
    raise FileNotFoundError("找不到 paper.png")

H, W = img.shape[:2]
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

# 1) 二值化：浅线也尽量保住
bw = cv2.adaptiveThreshold(
    gray, 255,
    cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
    cv2.THRESH_BINARY_INV,
    blockSize=45,
    C=10              # C 稍微小一点，通常更不容易吃掉浅线（你可以在 8~14 之间试）
)

# 2) 轻度去噪：别太重
bw = cv2.medianBlur(bw, 3)

# 3) 多尺度提横线：把“更短”的也覆盖进来（解决漏短线）
#    注意：小尺度会带来更多候选，但我们后面用“连线+细长过滤”压回去
denoms = [220, 180, 140, 110, 85, 65, 50, 38, 28, 22]
horiz = np.zeros_like(bw)

for d in denoms:
    kw = max(7, W // d)   # 允许更小核 -> 更不漏短线
    k = cv2.getStructuringElement(cv2.MORPH_RECT, (kw, 1))
    tmp = cv2.morphologyEx(bw, cv2.MORPH_OPEN, k)
    horiz = cv2.bitwise_or(horiz, tmp)

# 4) 关键：用“闭运算 closing”连断线（比单纯 dilation 更不容易把噪声连成线）
close_k = cv2.getStructuringElement(cv2.MORPH_RECT, (11, 1))
horiz = cv2.morphologyEx(horiz, cv2.MORPH_CLOSE, close_k)

# 5) 轮廓筛选：以“不漏”为主，阈值放宽
cnts, _ = cv2.findContours(horiz, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

out = np.zeros_like(horiz)
vis = img.copy()

min_len = max(15, int(W * 0.02))     # ✅ 降到 2%：短横线更不漏
max_h   = max(10, int(H * 0.03))     # 厚一点也先留着（不漏优先）
min_ratio = 3                        # ✅ 很宽松，避免把断裂后的线段筛掉

for c in cnts:
    x, y, w, h = cv2.boundingRect(c)

    if w < min_len:
        continue
    if h > max_h:
        continue
    if w / max(h, 1) < min_ratio:
        continue

    cv2.drawContours(out, [c], -1, 255, -1)

    y_mid = y + h // 2
    cv2.line(vis, (x, y_mid), (x + w, y_mid), (0, 0, 255), 2)

cv2.imwrite("all_horizontal_lines.png", out)
cv2.imwrite("paper_with_red_lines.png", vis)
print("已输出：all_horizontal_lines.png / paper_with_red_lines.png")