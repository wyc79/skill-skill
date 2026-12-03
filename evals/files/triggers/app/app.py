from flask import Flask, jsonify, request

from src.parser import parse_order

app = Flask(__name__)


@app.post("/orders")
def create_order():
    try:
        order = parse_order(request.get_data(as_text=True))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    return jsonify(order), 201


@app.get("/healthz")
def health():
    return "ok"
