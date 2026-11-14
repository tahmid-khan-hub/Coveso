import pandas as pd, glob, numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, confusion_matrix

def extra(X):
    P = X.reshape(-1, 21, 2)
    d = lambda a, b: np.linalg.norm(P[:, a] - P[:, b], axis=1)
    f = [d(4, 8), d(4, 12), d(4, 16), d(4, 20)]        # thumb to each fingertip
    f += [d(0, t) for t in (4, 8, 12, 16, 20)]          # each fingertip to wrist
    f += [d(t, k) for t, k in ((8, 5), (12, 9), (16, 13), (20, 17))]  # fingertip to knuckle
    return np.column_stack(f)

df = pd.concat([pd.read_csv(p, header=None) for p in glob.glob("data/*.csv")], ignore_index=True)
person, y, X = df[0], df[2], df.iloc[:, 3:].values
X = np.hstack([X, extra(X)])

scores = []
for p in sorted(person.unique()):
    test = (person == p).values
    m = RandomForestClassifier(n_estimators=100, n_jobs=-1)
    m.fit(X[~test], y[~test])
    pred = m.predict(X[test])
    acc = accuracy_score(y[test], pred)
    scores.append(acc)
    print(p, "accuracy:", round(acc, 3))
    print(confusion_matrix(y[test], pred, labels=m.classes_))
print("average:", round(sum(scores) / len(scores), 3))