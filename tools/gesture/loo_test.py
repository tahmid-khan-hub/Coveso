import pandas as pd, glob
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, confusion_matrix

files = glob.glob("data/*.csv")
df = pd.concat([pd.read_csv(p, header=None) for p in files], ignore_index=True)
person, y, X = df[0], df[2], df.iloc[:, 3:]

scores = []
for p in sorted(person.unique()):
    test = person == p
    m = RandomForestClassifier(n_estimators=100, n_jobs=-1)
    m.fit(X[~test], y[~test])
    pred = m.predict(X[test])
    acc = accuracy_score(y[test], pred)
    scores.append(acc)
    print(p, "accuracy:", round(acc, 3))
    print(confusion_matrix(y[test], pred, labels=m.classes_))

print("average:", round(sum(scores) / len(scores), 3))
print("classes:", list(m.classes_))