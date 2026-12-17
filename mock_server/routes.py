"""
mock_server/routes.py — In-memory mock REST API (17+ endpoints) for APITestPro demos.
"""

import json
import random
import time

from flask import Blueprint, jsonify, request

mock = Blueprint('mock', __name__, url_prefix='/mock')

USERS = [
    {"id": 1, "name": "Rohan Mehta", "email": "rohan@example.com", "role": "admin"},
    {"id": 2, "name": "Priya Sharma", "email": "priya@example.com", "role": "user"},
    {"id": 3, "name": "Arjun Singh", "email": "arjun@example.com", "role": "user"},
    {"id": 4, "name": "Neha Patel", "email": "neha@example.com", "role": "moderator"},
]
PRODUCTS = [
    {"id": 1, "name": "Laptop Pro X", "price": 79999, "stock": 15, "category": "Electronics"},
    {"id": 2, "name": "Wireless Mouse", "price": 1299, "stock": 82, "category": "Accessories"},
    {"id": 3, "name": "USB-C Hub", "price": 2499, "stock": 43, "category": "Accessories"},
    {"id": 4, "name": "Mechanical Keyboard", "price": 6999, "stock": 27, "category": "Accessories"},
    {"id": 5, "name": "4K Monitor", "price": 34999, "stock": 8, "category": "Electronics"},
]
ORDERS = [
    {"id": 1, "user_id": 1, "product_id": 2, "quantity": 2, "status": "delivered", "total": 2598},
    {"id": 2, "user_id": 2, "product_id": 1, "quantity": 1, "status": "processing", "total": 79999},
    {"id": 3, "user_id": 3, "product_id": 5, "quantity": 1, "status": "shipped", "total": 34999},
]


@mock.route('/health', methods=['GET'])
def health():
    """Health check endpoint."""
    return jsonify({
        "status": "ok",
        "message": "Mock API server running",
        "timestamp": time.time(),
    })


@mock.route('/login', methods=['POST'])
def login():
    """Authenticate mock user (password: password123)."""
    data = request.get_json(silent=True) or {}
    email = data.get('email', '')
    password = data.get('password', '')
    if not email or not password:
        return jsonify({"status": "error", "message": "Email and password required"}), 400
    user = next((u for u in USERS if u['email'] == email), None)
    if user and password == 'password123':
        return jsonify({
            "status": "success",
            "token": "mock_jwt_token_abc123",
            "user": user,
        })
    return jsonify({"status": "error", "message": "Invalid credentials"}), 401


@mock.route('/users', methods=['GET'])
def get_users():
    """List all mock users."""
    return jsonify({"status": "success", "count": len(USERS), "users": USERS})


@mock.route('/users/<int:uid>', methods=['GET'])
def get_user(uid):
    """Get user by id."""
    user = next((u for u in USERS if u['id'] == uid), None)
    if user:
        return jsonify({"status": "success", "user": user})
    return jsonify({"status": "error", "message": "User not found"}), 404


@mock.route('/users', methods=['POST'])
def create_user():
    """Create a new mock user (in-memory)."""
    data = request.get_json(silent=True) or {}
    if not data.get('name') or not data.get('email'):
        return jsonify({"status": "error", "message": "name and email required"}), 400
    new_id = max((u['id'] for u in USERS), default=0) + 1
    new_user = {
        "id": new_id,
        "name": data['name'],
        "email": data['email'],
        "role": data.get('role', 'user'),
    }
    USERS.append(new_user)
    return jsonify({"status": "success", "message": "User created", "user": new_user}), 201


@mock.route('/users/<int:uid>', methods=['PUT'])
def update_user(uid):
    """Update mock user fields."""
    data = request.get_json(silent=True) or {}
    for i, user in enumerate(USERS):
        if user['id'] == uid:
            updated = {**user, **{k: v for k, v in data.items() if k != 'id'}, 'id': uid}
            USERS[i] = updated
            return jsonify({"status": "success", "message": "User updated", "user": updated})
    return jsonify({"status": "error", "message": "User not found"}), 404


@mock.route('/users/<int:uid>', methods=['DELETE'])
def delete_user(uid):
    """Delete mock user from in-memory store."""
    for i, user in enumerate(USERS):
        if user['id'] == uid:
            removed = USERS.pop(i)
            return jsonify({"status": "success", "message": f"User {uid} deleted", "user": removed})
    return jsonify({"status": "error", "message": "User not found"}), 404


@mock.route('/products', methods=['GET'])
def get_products():
    """List products with optional category filter."""
    category = request.args.get('category')
    items = [p for p in PRODUCTS if p['category'] == category] if category else PRODUCTS
    return jsonify({"status": "success", "count": len(items), "products": items})


@mock.route('/products/<int:pid>', methods=['GET'])
def get_product(pid):
    """Get product by id."""
    product = next((p for p in PRODUCTS if p['id'] == pid), None)
    if product:
        return jsonify({"status": "success", "product": product})
    return jsonify({"status": "error", "message": "Product not found"}), 404


@mock.route('/products/<int:pid>', methods=['PATCH'])
def patch_product(pid):
    """Partially update a product (PATCH — only supplied fields change)."""
    data = request.get_json(silent=True) or {}
    for i, product in enumerate(PRODUCTS):
        if product['id'] == pid:
            updated = {**product, **{k: v for k, v in data.items() if k != 'id'}}
            PRODUCTS[i] = updated
            return jsonify({
                "status": "success",
                "message": "Product partially updated",
                "product": updated,
            })
    return jsonify({"status": "error", "message": "Product not found"}), 404


@mock.route('/products', methods=['POST'])
def create_product():
    """Create a new mock product."""
    data = request.get_json(silent=True) or {}
    new_id = max((p['id'] for p in PRODUCTS), default=0) + 1
    new_p = {"id": new_id, **data}
    PRODUCTS.append(new_p)
    return jsonify({"status": "success", "message": "Product created", "product": new_p}), 201


@mock.route('/orders', methods=['GET'])
def get_orders():
    """List all mock orders."""
    return jsonify({"status": "success", "count": len(ORDERS), "orders": ORDERS})


@mock.route('/orders/<int:oid>', methods=['GET'])
def get_order(oid):
    """Get order by id."""
    order = next((o for o in ORDERS if o['id'] == oid), None)
    if order:
        return jsonify({"status": "success", "order": order})
    return jsonify({"status": "error", "message": "Order not found"}), 404


@mock.route('/orders', methods=['POST'])
def create_order():
    """Place a new mock order."""
    data = request.get_json(silent=True) or {}
    new_id = max((o['id'] for o in ORDERS), default=0) + 1
    new_order = {"id": new_id, **data, "status": data.get("status", "pending")}
    ORDERS.append(new_order)
    return jsonify({"status": "success", "message": "Order placed", "order": new_order}), 201


@mock.route('/orders/<int:oid>/status', methods=['PUT'])
def update_order_status(oid):
    """Update order status."""
    data = request.get_json(silent=True) or {}
    status = data.get('status', 'processing')
    for i, order in enumerate(ORDERS):
        if order['id'] == oid:
            ORDERS[i] = {**order, 'status': status}
            return jsonify({"status": "success", "order_id": oid, "new_status": status, "order": ORDERS[i]})
    return jsonify({"status": "error", "message": "Order not found"}), 404


@mock.route('/error/400', methods=['GET'])
def mock_400():
    """Simulate HTTP 400."""
    return jsonify({"status": "error", "message": "Bad Request - missing required fields"}), 400


@mock.route('/error/401', methods=['GET'])
def mock_401():
    """Simulate HTTP 401."""
    return jsonify({"status": "error", "message": "Unauthorized - invalid or missing token"}), 401


@mock.route('/error/403', methods=['GET'])
def mock_403():
    """Simulate HTTP 403."""
    return jsonify({"status": "error", "message": "Forbidden - insufficient permissions"}), 403


@mock.route('/error/404', methods=['GET'])
def mock_404():
    """Simulate HTTP 404."""
    return jsonify({"status": "error", "message": "Resource not found"}), 404


@mock.route('/error/500', methods=['GET'])
def mock_500():
    """Simulate HTTP 500."""
    return jsonify({"status": "error", "message": "Internal Server Error"}), 500


@mock.route('/slow', methods=['GET'])
def mock_slow():
    """Simulate slow response (delay query param, max 5s)."""
    try:
        delay = float(request.args.get('delay', 2))
    except (TypeError, ValueError):
        delay = 2
    delay = min(max(delay, 0), 5)
    time.sleep(delay)
    return jsonify({"status": "success", "message": f"Responded after {delay}s delay"})
