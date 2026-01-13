import math

def distance(a, b):
    return math.sqrt((a.x - b.x)**2 + (a.y - b.y)**2)

class MLGesture:
    """Simple rule-based ML gesture classifier based on landmark distances"""
    def classify(self, lm):
        palm = lm[0]
        index = lm[8]
        middle = lm[12]

        d1 = distance(palm, index)
        d2 = distance(palm, middle)

        if d1 > 0.35 and d2 > 0.35:
            return "OPEN_PALM"
        elif d1 < 0.20 and d2 < 0.20:
            return "FIST"
        else:
            return "UNKNOWN"
