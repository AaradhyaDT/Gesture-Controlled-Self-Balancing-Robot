import cv2

def draw_dashboard(frame, data: dict):
    """Draw a simple info panel on the frame"""
    y = 30
    for key, value in data.items():
        cv2.putText(frame, f"{key}: {value}",
                    (30, y),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    1,
                    (0, 0, 0),
                    2)
        y += 30
