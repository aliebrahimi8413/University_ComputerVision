import cv2
import numpy as np

img = cv2.imread("photo_2026-10-18_02-57-03.jpg")
imgSize = (340, 240)

print(img.shape)
cv2.imshow("My Image", cv2.resize(img, imgSize))

grayImg = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

print(grayImg.shape)
cv2.imshow("Gray Image", cv2.resize(grayImg, imgSize))

cv2.moveWindow("My Image", 0, 0)
cv2.moveWindow("Gray Image", 340, 0)

for gamma in np.arange(.5, 2.5, .5):

    height, width = grayImg.shape
    for i in range(height):
        for n in range(width):
            grayImg[i, n] = ((grayImg[i, n]/ 255) ** gamma) * 255

    cv2.imshow(f"Gray Image Effects Gamma:{gamma}", cv2.resize(grayImg, imgSize))

    cv2.moveWindow(f"Gray Image Effects Gamma:{gamma}", int((gamma-0.5)*imgSize[0]*2), imgSize[1]+20)

cv2.waitKey(0)
cv2.destroyAllWindows()

