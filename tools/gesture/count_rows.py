import pandas as pd, glob
df = pd.concat([pd.read_csv(p, header=None) for p in glob.glob("data/*.csv")], ignore_index=True)
print(df.groupby([0, 2]).size().unstack(fill_value=0))
print("total rows:", len(df))