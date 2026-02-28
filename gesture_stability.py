class GestureStability:
    def __init__(self, stable_frames=6):
        self.stable_frames = stable_frames
        self.history = []

    def update(self, cmd):
        self.history.append(cmd)

        if len(self.history) > self.stable_frames:
            self.history.pop(0)

        if self.history.count(self.history[0]) == len(self.history):
            return self.history[0]

        return None