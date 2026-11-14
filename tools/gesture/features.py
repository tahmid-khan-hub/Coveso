import numpy as np

def extra(X):
    P = X.reshape(-1, 21, 2)
    d = lambda a, b: np.linalg.norm(P[:, a] - P[:, b], axis=1)
    f = [d(4, 8), d(4, 12), d(4, 16), d(4, 20)]
    f += [d(0, t) for t in (4, 8, 12, 16, 20)]
    f += [d(t, k) for t, k in ((8, 5), (12, 9), (16, 13), (20, 17))]
    return np.column_stack(f)

def full_features(base42):
    # base42 = output of get_features (42 numbers)
    X = np.array(base42).reshape(1, -1)
    return np.hstack([X, extra(X)])[0] # 55 numbers