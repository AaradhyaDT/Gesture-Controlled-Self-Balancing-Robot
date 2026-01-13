import cv2

def draw_dashboard(frame, data: dict):
    """
    Draw a readable dashboard on the frame with dynamic font size
    and spacing, handling nested dictionaries.
    """
    height, width = frame.shape[:2]
    
    # Font settings (scale with frame height)
    font = cv2.FONT_HERSHEY_SIMPLEX
    font_scale = max(0.4, height / 720 * 0.6)  # larger for bigger frames
    thickness = 2
    line_spacing = int(height * 0.05)  # 5% of frame height between lines
    
    # Starting position
    x = int(width * 0.01)  # 1% margin from left
    y = int(height * 0.05) # 5% margin from top
    
    def draw_item(key, value, x_offset=0):
        nonlocal y
        if isinstance(value, dict):
            cv2.putText(frame, f"{key}:", (x + x_offset, y), font, font_scale, (0, 0, 0), thickness)
            y += line_spacing
            for subkey, subval in value.items():
                draw_item(subkey, subval, x_offset + int(width * 0.03))  # indent nested items
        else:
            cv2.putText(frame, f"{key}: {value}", (x + x_offset, y), font, font_scale, (0, 0, 0), thickness)
            y += line_spacing
    
    for key, value in data.items():
        draw_item(key, value)
