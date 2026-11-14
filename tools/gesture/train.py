import pandas as pd, glob, joblib, numpy as np
from features import extra
from sklearn.ensemble import RandomForestClassifier

files = glob.glob("data/*.csv")
df = pd.concat([pd.read_csv(p, header=None) for p in files], ignore_index=True)
y = df[2]
X = df.iloc[:, 3:].values
X = np.hstack([X, extra(X)]) # 42 + 13 = 55 numbers

m = RandomForestClassifier(n_estimators=100, min_samples_leaf=3, n_jobs=-1)
m.fit(X, y)

joblib.dump(m, "models/gesture_model.joblib", compress=3)
print("trained on", len(X), "rows, features:", X.shape[1])
print("classes:", list(m.classes_))