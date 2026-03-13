class GestureStability:
    def __init__(self, stable_frames=6):
        self.stable_frames = stable_frames
        self.last_gesture = None
        self.counter = 0

    def update(self, gesture):
        if gesture == self.last_gesture:
            self.counter += 1
        else:
            self.counter = 0
            self.last_gesture = gesture

        if self.counter >= self.stable_frames:
            return gesture

        return None