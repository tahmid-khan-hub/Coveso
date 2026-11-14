import pandas as pd, glob, numpy as np
df = pd.concat([pd.read_csv(p, header=None) for p in glob.glob("data/*.csv")], ignore_index=True)
person, y, X = df[0], df[2], df.iloc[:, 3:].values
# thumb tip = point 4, index tip = point 8
d = np.hypot(X[:, 8] - X[:, 16], X[:, 9] - X[:, 17])
df["d"] = d
print(df.groupby([0, 2])["d"].mean().unstack().round(2))