import math

class MLGesture:
    """Robust gesture classifier for BOTH hands using MediaPipe landmarks"""

    @staticmethod
    def _dist(a, b):
        return (a.x - b.x) ** 2 + (a.y - b.y) ** 2

    def get_fingers(self, lm):
        """
        Returns [thumb, index, middle, ring, pinky]
        1 = extended, 0 = folded
        """

        fingers = []

        wrist = lm[0]

        # ---- THUMB (distance-based, works for both hands) ----
        thumb_tip = lm[4]
        thumb_mcp = lm[2]

        thumb_extended = self._dist(wrist, thumb_tip) > self._dist(wrist, thumb_mcp)
        fingers.append(1 if thumb_extended else 0)

        # ---- OTHER FINGERS (vertical test) ----
        fingers.append(1 if lm[8].y  < lm[6].y  else 0)   # index
        fingers.append(1 if lm[12].y < lm[10].y else 0)   # middle
        fingers.append(1 if lm[16].y < lm[14].y else 0)   # ring
        fingers.append(1 if lm[20].y < lm[18].y else 0)   # pinky

        return fingers

    def classify(self, lm):
        fingers = self.get_fingers(lm)

        # ---- FAST PATTERN MATCHING ----
        if fingers == [1, 1, 1, 1, 1]:
            return "OPEN_PALM"

        if fingers == [0, 0, 0, 0, 0]:
            return "FIST"

        if fingers == [0, 1, 1, 0, 0]:
            return "PEACE"
        
        # THUMBS DOWN
        if fingers == [1, 0, 0, 0, 0] and lm[4].y > lm[0].y:
            return "THUMBS_DOWN"

        if fingers == [1, 0, 0, 0, 0]:
            return "THUMB_UP"

        if fingers == [0, 1, 0, 0, 1]:
            return "ROCK_SIGN"

        if fingers == [1, 0, 0, 0, 1]:
            return "CALL_ME"

        if fingers == [0, 1, 0, 0, 0]:
            return "POINTING"

        # ---- OK gesture (thumb touching index) ----
        if self._dist(lm[4], lm[8]) < 0.002:
            return "OK"

        return "UNKNOWN"
