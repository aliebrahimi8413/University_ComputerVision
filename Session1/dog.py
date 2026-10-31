import cv2

image = cv2.imread("Dog.jpg")

print(image.shape)

cv2.imshow("dog", image)

cv2.waitKey()