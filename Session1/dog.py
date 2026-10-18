import cv2

image = cv2.imread("Dog2.jpg")

print(image.shape)

cv2.imshow("image", image)

cv2.waitKey()