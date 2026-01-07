import cv2

def draw_dashboard(frame, data):
    y = 30
    for hand, info in data.items():
        text = f"{hand}: Fingers={info['Fingers']} CMD={info['CMD']} Speed={info['Speed']}"
        cv2.putText(frame, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (20,55,20), 2)
        y += 30
