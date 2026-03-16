# ml_gesture.py — V7
#
# get_fingers() is a public method called directly by main.py.
# classify() is called separately for dashboard display only.
#
# Changes from V6.5 (for V7):
#   [V6.6-5] Thumb detection rewritten. The old distance-based check
#             (dist(wrist, tip) > dist(wrist, mcp)) incorrectly reports
#             the thumb as extended on a closed fist because the tip is
#             still far from the wrist when the thumb is tucked sideways.
#
#             New approach — two conditions must BOTH be true for extended:
#               - x-axis: tip vs IP joint (lm3), direction depends on hand side
#               - y-axis: tip above MCP (lm2) — catches downward tuck
#
#             get_fingers() now accepts raw_label ("Left" or "Right" as
#             reported by MediaPipe, before the selfie-view swap in main.py).
#             The x-axis direction is keyed off raw_label, which is
#             geometrically correct regardless of mirroring.


class MLGesture:
    """Hand gesture classifier using MediaPipe landmarks."""

    @staticmethod
    def _dist(a, b):
        return (a.x - b.x) ** 2 + (a.y - b.y) ** 2

    def get_fingers(self, lm, raw_label: str = "Right") -> list:
        """
        Returns [thumb, index, middle, ring, pinky] — 1=extended, 0=folded.

        raw_label: MediaPipe's original handedness label ("Left" or "Right"),
                   BEFORE the selfie-view swap applied in main.py.
                   This is geometrically correct for the x-axis thumb check.

        Called by main.py for finger-count command mapping.
        Only the SUM of the returned list matters for control.
        """
        fingers = []

        # ---- THUMB ----
        # Landmarks:
        #   lm[4] = thumb tip
        #   lm[3] = thumb IP joint  (one joint below tip)
        #   lm[2] = thumb MCP       (base of thumb)
        #
        # MediaPipe "Right" hand — thumb is on the left side of the image
        # (in a mirrored feed this is the user's actual right hand):
        #   extended → tip.x < IP.x
        # MediaPipe "Left" hand — thumb on the right side of image:
        #   extended → tip.x > IP.x
        # Both: also require tip.y < MCP.y (not tucked downward)
        if raw_label == "Right":
            thumb_x_ok = lm[4].x < lm[3].x
        else:
            thumb_x_ok = lm[4].x > lm[3].x

        thumb_y_ok = lm[4].y < lm[2].y   # tip above MCP base

        fingers.append(1 if (thumb_x_ok and thumb_y_ok) else 0)

        # ---- OTHER FOUR FINGERS — vertical tip-vs-PIP test ----
        fingers.append(1 if lm[8].y  < lm[6].y  else 0)   # index
        fingers.append(1 if lm[12].y < lm[10].y else 0)   # middle
        fingers.append(1 if lm[16].y < lm[14].y else 0)   # ring
        fingers.append(1 if lm[20].y < lm[18].y else 0)   # pinky

        return fingers

    def classify(self, lm, raw_label: str = "Right") -> str:
        """
        Returns a human-readable gesture label for dashboard display only.
        This return value has NO effect on the command sent to the robot.
        """
        fingers = self.get_fingers(lm, raw_label)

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
