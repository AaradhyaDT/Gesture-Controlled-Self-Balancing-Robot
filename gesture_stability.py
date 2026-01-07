class GestureStability:
    def __init__(self, buffer_size=5):
        self.buffer_size = buffer_size
        self.buffer = []

    def update(self, cmd):
        self.buffer.append(cmd)
        if len(self.buffer) > self.buffer_size:
            self.buffer.pop(0)

        if all(x == self.buffer[0] for x in self.buffer):
            return self.buffer[0]
        return None
