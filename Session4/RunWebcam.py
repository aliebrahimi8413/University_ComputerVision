import cv2 as cv

cap = cv.VideoCapture(0)

while True:
    ret, frame = cap.read()
    cv.imshow('Webcam', frame)
    if cv.waitKey(20) & 0xFF==27:
        break

cap.release()
cv.destroyAllWindows()