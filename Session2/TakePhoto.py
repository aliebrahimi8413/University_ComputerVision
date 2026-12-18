import cv2

cap = cv2.VideoCapture(0)

while True:

    ret, frame = cap.read()

    if not ret:
        break

    cv2.imshow("Camera", frame)

    cv2.imwrite("Tamplate2.png", frame)
    break

cap.release()
cv2.destroyAllWindows()