import cv2
import csv

rows = list(csv.reader(open("dataset/mixed/truth.csv")))[1:20]   # ۵ نمونه‌ی اول
for row in rows:
    img = cv2.imread("dataset/mixed/" + row[0])
    cx = float(row[1])
    cy = float(row[2])
    cv2.circle(img, (int(cx), int(cy)), 6, (0, 0, 255), -1)   # نقطه‌ی قرمز
    cv2.imshow("check", img)
    cv2.waitKey(0)
cv2.destroyAllWindows()

