"""
mock_server/routes.py — In-memory mock REST API (17+ endpoints) for APITestPro demos.
"""

import time
import copy
import math
import threading
from functools import wraps

from flask import Blueprint, jsonify, request

mock = Blueprint('mock', __name__, url_prefix='/mock')
_state_lock = threading.RLock()
MAX_MOCK_RECORDS = 100


def _json_object():
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else None


def _valid_text(value, limit=120):
    return isinstance(value, str) and bool(value.strip()) and len(value.strip()) <= limit


def _valid_nonnegative_number(value):
    return (
        isinstance(value, (int, float)) and not isinstance(value, bool)
        and math.isfinite(value) and value >= 0
    )


def _locked(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        with _state_lock:
            return view(*args, **kwargs)
    return wrapped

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
_DEFAULT_USERS = copy.deepcopy(USERS)
_DEFAULT_PRODUCTS = copy.deepcopy(PRODUCTS)
_DEFAULT_ORDERS = copy.deepcopy(ORDERS)


@mock.route('/reset', methods=['POST'])
def reset_mock_data():
    """Restore the process-local mock API to its sample records."""
    global USERS, PRODUCTS, ORDERS
    with _state_lock:
        USERS = copy.deepcopy(_DEFAULT_USERS)
        PRODUCTS = copy.deepcopy(_DEFAULT_PRODUCTS)
        ORDERS = copy.deepcopy(_DEFAULT_ORDERS)
    return jsonify({'status': 'success', 'message': 'Mock data restored to defaults'})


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
    data = _json_object() or {}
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
@_locked
def create_user():
    """Create a new mock user (in-memory)."""
    data = _json_object()
    if data is None or not _valid_text(data.get('name')) or not _valid_text(data.get('email'), 254):
        return jsonify({"status": "error", "message": "A valid name and email are required"}), 400
    if len(USERS) >= MAX_MOCK_RECORDS:
        return jsonify({"status": "error", "message": "Mock user limit reached; reset sample data"}), 409
    new_id = max((u['id'] for u in USERS), default=0) + 1
    new_user = {
        "id": new_id,
        "name": data['name'],
        "email": data['email'],
        "role": data.get('role', 'user') if _valid_text(data.get('role', 'user'), 32) else 'user',
    }
    USERS.append(new_user)
    return jsonify({"status": "success", "message": "User created", "user": new_user}), 201


@mock.route('/users/<int:uid>', methods=['PUT'])
@_locked
def update_user(uid):
    """Update mock user fields."""
    data = _json_object()
    if data is None or any(
        key in data and not _valid_text(data[key], 254 if key == 'email' else 120)
        for key in ('name', 'email')
    ):
        return jsonify({"status": "error", "message": "User fields must be valid strings"}), 400
    for i, user in enumerate(USERS):
        if user['id'] == uid:
            changes = {k: v for k, v in data.items() if k in {'name', 'email', 'role'}}
            if 'role' in changes and not _valid_text(changes['role'], 32):
                return jsonify({"status": "error", "message": "User role must be a valid string"}), 400
            updated = {**user, **changes, 'id': uid}
            USERS[i] = updated
            return jsonify({"status": "success", "message": "User updated", "user": updated})
    return jsonify({"status": "error", "message": "User not found"}), 404


@mock.route('/users/<int:uid>', methods=['DELETE'])
@_locked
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
@_locked
def patch_product(pid):
    """Partially update a product (PATCH — only supplied fields change)."""
    data = _json_object()
    if data is None:
        return jsonify({"status": "error", "message": "A JSON object is required"}), 400
    if 'name' in data and not _valid_text(data['name']):
        return jsonify({"status": "error", "message": "Product name must be a non-empty string"}), 400
    if 'price' in data and not _valid_nonnegative_number(data['price']):
        return jsonify({"status": "error", "message": "Product price must be non-negative"}), 400
    if 'stock' in data and (not isinstance(data['stock'], int) or isinstance(data['stock'], bool) or data['stock'] < 0):
        return jsonify({"status": "error", "message": "Product stock must be a non-negative integer"}), 400
    for i, product in enumerate(PRODUCTS):
        if product['id'] == pid:
            changes = {k: v for k, v in data.items() if k in {'name', 'price', 'stock', 'category'}}
            if 'category' in changes and not _valid_text(changes['category'], 80):
                return jsonify({"status": "error", "message": "Product category must be a valid string"}), 400
            updated = {**product, **changes, 'id': pid}
            PRODUCTS[i] = updated
            return jsonify({
                "status": "success",
                "message": "Product partially updated",
                "product": updated,
            })
    return jsonify({"status": "error", "message": "Product not found"}), 404


@mock.route('/products', methods=['POST'])
@_locked
def create_product():
    """Create a new mock product."""
    data = _json_object()
    if data is None or not _valid_text(data.get('name')):
        return jsonify({"status": "error", "message": "A valid product name is required"}), 400
    if 'price' in data and not _valid_nonnegative_number(data['price']):
        return jsonify({"status": "error", "message": "Product price must be non-negative"}), 400
    if len(PRODUCTS) >= MAX_MOCK_RECORDS:
        return jsonify({"status": "error", "message": "Mock product limit reached; reset sample data"}), 409
    new_id = max((p['id'] for p in PRODUCTS), default=0) + 1
    if 'stock' in data and (not isinstance(data['stock'], int) or isinstance(data['stock'], bool) or data['stock'] < 0):
        return jsonify({"status": "error", "message": "Product stock must be a non-negative integer"}), 400
    if 'category' in data and not _valid_text(data['category'], 80):
        return jsonify({"status": "error", "message": "Product category must be a valid string"}), 400
    new_p = {
        'id': new_id,
        'name': data['name'].strip(),
        'price': data.get('price', 0),
        'stock': data.get('stock', 0),
        'category': data.get('category', 'General'),
    }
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
@_locked
def create_order():
    """Place a new mock order."""
    data = _json_object()
    if data is None or any(
        not isinstance(data.get(key), int) or isinstance(data.get(key), bool) or data.get(key) < 1
        for key in ('user_id', 'product_id', 'quantity')
    ):
        return jsonify({"status": "error", "message": "user_id, product_id, and quantity must be positive integers"}), 400
    if len(ORDERS) >= MAX_MOCK_RECORDS:
        return jsonify({"status": "error", "message": "Mock order limit reached; reset sample data"}), 409
    if not any(user['id'] == data['user_id'] for user in USERS):
        return jsonify({"status": "error", "message": "User not found"}), 404
    if not any(product['id'] == data['product_id'] for product in PRODUCTS):
        return jsonify({"status": "error", "message": "Product not found"}), 404
    if 'status' in data and not _valid_text(data['status'], 32):
        return jsonify({"status": "error", "message": "Order status must be a valid string"}), 400
    new_id = max((o['id'] for o in ORDERS), default=0) + 1
    new_order = {
        'id': new_id,
        'user_id': data['user_id'],
        'product_id': data['product_id'],
        'quantity': data['quantity'],
        'status': data.get('status', 'pending'),
    }
    ORDERS.append(new_order)
    return jsonify({"status": "success", "message": "Order placed", "order": new_order}), 201


@mock.route('/orders/<int:oid>/status', methods=['PUT'])
@_locked
def update_order_status(oid):
    """Update order status."""
    data = _json_object()
    status = data.get('status', 'processing') if data is not None else None
    if not _valid_text(status, 32):
        return jsonify({"status": "error", "message": "A valid order status is required"}), 400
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

