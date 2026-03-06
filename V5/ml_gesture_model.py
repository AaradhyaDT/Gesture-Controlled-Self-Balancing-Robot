import joblib
import numpy as np

class MLGestureModel:

    def __init__(self):
        self.model = joblib.load("gesture_model.pkl")

    def extract_features(self, lm):

        features = []

        for p in lm:
            features.extend([p.x, p.y, p.z])

        return np.array(features).reshape(1, -1)

    def classify(self, landmarks):

        features = self.extract_features(landmarks)

        pred = self.model.predict(features)[0]
        prob = max(self.model.predict_proba(features)[0])

        return pred, prob