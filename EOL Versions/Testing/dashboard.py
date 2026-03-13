import cv2

def draw_dashboard(frame, command):

    h, w, _ = frame.shape

    cv2.rectangle(frame, (0, h-80), (w, h), (0, 0, 0), -1)

    if command == 'F':
        text = "FORWARD"
        color = (0, 255, 0)

    elif command == 'B':
        text = "BACKWARD"
        color = (0, 0, 255)

    elif command == 'E':
        text = "EMERGENCY STOP"
        color = (0, 0, 255)

    else:
        text = "IDLE"
        color = (255, 255, 255)

    cv2.putText(
        frame,
        text,
        (30, h-30),
        cv2.FONT_HERSHEY_SIMPLEX,
        1,
        color,
        2
    )