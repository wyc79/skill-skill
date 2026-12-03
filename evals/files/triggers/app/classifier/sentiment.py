"""TF-IDF + logistic regression sentiment model for support emails."""
import csv
import pickle

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline


def load(path):
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    return [r["text"] for r in rows], [r["label"] for r in rows]


def train(path="classifier/data/train.csv", out="classifier/model.pkl"):
    x, y = load(path)
    model = make_pipeline(TfidfVectorizer(), LogisticRegression(max_iter=1000)).fit(x, y)
    pickle.dump(model, open(out, "wb"))
    return model
