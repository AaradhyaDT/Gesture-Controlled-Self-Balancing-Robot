# ml_gesture.py 	6 V6.5
#
# get_fingers() is a public method called directly by main.py.
# classify() is called separately for dashboard display only.
# No logic has changed from V6.4.


class MLGesture:
    """Hand gesture classifier using MediaPipe landmarks."""

    @staticmethod
    def _dist(a, b):
        return (a.x - b.x) ** 2 + (a.y - b.y) ** 2

    def get_fingers(self, lm) -> list:
        """
        Returns [thumb, index, middle, ring, pinky] 	6 1=extended, 0=folded.

        Called by main.py for finger-count command mapping.
        Only the SUM of the returned list matters for control.
        """
        fingers = []
        wrist   = lm[0]

        # Thumb 	6 distance-based, works for both hands
        thumb_extended = self._dist(wrist, lm[4]) > self._dist(wrist, lm[2])
        fingers.append(1 if thumb_extended else 0)

        # Other four fingers 	6 vertical tip-vs-pip test
        fingers.append(1 if lm[8].y  < lm[6].y  else 0)   # index
        fingers.append(1 if lm[12].y < lm[10].y else 0)   # middle
        fingers.append(1 if lm[16].y < lm[14].y else 0)   # ring
        fingers.append(1 if lm[20].y < lm[18].y else 0)   # pinky

        return fingers

    def classify(self, lm) -> str:
        """
        Returns a human-readable gesture label for dashboard display only.
        This return value has NO effect on the command sent to the robot.
        """
        fingers = self.get_fingers(lm)

        if fingers == [1, 1, 1, 1, 1]: return "OPEN_PALM"
        if fingers == [0, 0, 0, 0, 0]: return "FIST"
        if fingers == [0, 1, 1, 0, 0]: return "PEACE"
        if fingers == [1, 0, 0, 0, 0] and lm[4].y > lm[0].y: return "THUMBS_DOWN"
        if fingers == [1, 0, 0, 0, 0]: return "THUMB_UP"
        if fingers == [0, 1, 0, 0, 1]: return "ROCK_SIGN"
        if fingers == [1, 0, 0, 0, 1]: return "CALL_ME"
        if fingers == [0, 1, 0, 0, 0]: return "POINTING"
        if self._dist(lm[4], lm[8]) < 0.002: return "OK"

        return "UNKNOWN"