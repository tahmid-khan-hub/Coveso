import pandas as pd, glob, numpy as np, time
from features import extra
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score

df = pd.concat([pd.read_csv(p, header=None) for p in glob.glob("data/*.csv")], ignore_index=True)
person, y = df[0].values, df[2].values
X = df.iloc[:, 3:].values
X = np.hstack([X, extra(X)])

models = {
    "random_forest": lambda: RandomForestClassifier(n_estimators=100, n_jobs=-1),
    "small_nn": lambda: make_pipeline(StandardScaler(), MLPClassifier(hidden_layer_sizes=(64, 32), max_iter=300)),
    "svm": lambda: make_pipeline(StandardScaler(), SVC()),
}

for name, make in models.items():
    scores, t0 = [], time.time()
    for p in sorted(set(person)):
        test = person == p
        tr = np.where(~test)[0]
        if name == "svm":
            tr = tr[::5] # every 5th row, to save time
        m = make().fit(X[tr], y[tr])
        scores.append(accuracy_score(y[test], m.predict(X[test])))
    print(name, [round(s, 3) for s in scores],
        "avg:", round(np.mean(scores), 3),
        "min:", round(min(scores), 3),
        "time:", int(time.time() - t0), "s")