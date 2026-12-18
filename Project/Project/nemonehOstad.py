#real time template detection
#Mahdi Alinaghizadeh Ardestani
#www.tvu.ac.iter

#import necesery libraries
import cv2
import numpy as np
import imutils

#define Font
font = cv2.FONT_HERSHEY_SIMPLEX
# Specify a threshold
threshold = 0.7

#define capture and Template Image
cap = cv2.VideoCapture(0)
template = cv2.imread('template4.png', 0)

if template is None:
    raise FileNotFoundError('template4.png not found')

while True:
    ret, frame = cap.read()

    if not ret:
        break

    img_gray = cv2.cvtColor(hsv, cv2.COLOR_BGR2GRAY)

    best_val = -1
    best_loc = None
    best_w = 0
    best_h = 0

    #scale the template between 0.05 to 1 with 20 point
    for scale in np.linspace(0.05, 1, 20)[::-1]:
        new_width = int(template.shape[1] * scale)
        if new_width < 1:
            continue

        template_resize = imutils.resize(template, width = int(template.shape[1] * scale))

        #Store width and height of template in w and h
        h, w = template_resize.shape
        #break the while loop if main image is smaller than template image
        if img_gray.shape[0] < h or img_gray.shape[1] < w:
            continue
        #Perform match operations
        res = cv2.matchTemplate(img_gray, template_resize, cv2.TM_CCOEFF_NORMED)

        min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(res)

        if max_val > best_val:
            best_val = max_val
            best_loc = max_loc
            best_w = w
            best_h = h


# Store the coordinates of matched area in a numpy array

# Draw a rectangle around the matched region

    if best_loc is not None and best_val > threshold:
        pt = best_loc
        cv2.rectangle(frame, pt, (pt[0] + best_w, pt[1] + best_h), (0, 255, 0), 3)

        center_x = pt[0] + best_w // 2
        center_y = pt[1] + best_h // 2
        cv2.putText(frame, f'({center_x}, {center_y})', (pt[0], pt[1] - 10),font, 0.6, (0, 255, 0), 2, cv2.LINE_AA)
                    


    cv2.imshow("tracking", frame)

    k = cv2.waitKey(5) & 0xFF
    if k == 27:
        break

cv2.destroyAllWindows()
cap.release()