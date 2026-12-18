import cv2, numpy as np
rng = np.random.default_rng(0)
img = cv2.GaussianBlur((rng.random((300, 400)) * 80).astype(np.uint8), (5, 5), 0)
tpl = np.zeros((60, 90), np.uint8)
cv2.rectangle(tpl, (5, 5), (85, 55), 200, -1)
cv2.putText(tpl, "AB", (15, 45), cv2.FONT_HERSHEY_SIMPLEX, 1.3, 40, 3)
cv2.circle(tpl, (70, 20), 8, 255, -1)
img[100:160, 150:240] = tpl
cv2.imwrite("image.png", img)
cv2.imwrite("template.png", tpl)