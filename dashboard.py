import cv2

def draw_dashboard(frame, command):
    h, w, _ = frame.shape

    # Top Panel
    cv2.rectangle(frame, (0, 0), (w, 90), (30, 30, 30), -1)

    cv2.putText(frame, "SELF BALANCING BOT - V6",
                (20, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 255),
                2)

    # Command color logic
    if command == 'E':
        color = (0, 0, 255)
        text = "EMERGENCY STOP"
    elif command == 'S':
        color = (255, 255, 255)
        text = "STOP"
    elif command == 'F':
        color = (0, 255, 0)
        text = "FORWARD"
    elif command == 'B':
        color = (0, 255, 0)
        text = "BACKWARD"
    elif command == 'L':
        color = (0, 255, 0)
        text = "LEFT"
    elif command == 'R':
        color = (0, 255, 0)
        text = "RIGHT"
    else:
        color = (255, 255, 255)
        text = "UNKNOWN"

    cv2.putText(frame, f"COMMAND: {text}",
                (20, 70),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.9,
                color,
                2)

    # Red border on emergency
    if command == 'E':
        cv2.rectangle(frame, (0, 0), (w, h), (0, 0, 255), 6)