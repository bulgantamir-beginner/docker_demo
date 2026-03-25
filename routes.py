from datetime import datetime, timezone
from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
from extensions import db
from tasks import notify_order_placed, notify_status_change
from models import User, Restaurant, MenuItem, Order, OrderItem, Delivery

api = Blueprint("api", __name__)


def err(msg, code=400):
    return jsonify({"error": msg}), code


def ok(data, code=200):
    return jsonify(data), code


# ── Health ────────────────────────────────────────────────
@api.get("/health")
def health():
    return ok({"status": "ok"})


# ── Auth ──────────────────────────────────────────────────
@api.post("/auth/register")
def register():
    d = request.get_json()
    if not d or not d.get("email") or not d.get("password"):
        return err("email and password required")
    if User.query.filter_by(email=d["email"]).first():
        return err("email already registered")
    user = User(
        email=d["email"],
        password_hash=generate_password_hash(d["password"]),
        role=d.get("role", "customer"),
    )
    db.session.add(user)
    db.session.commit()
    token = create_access_token(identity=user.id)
    return ok({"token": token, "user": user.to_dict()}, 201)


@api.post("/auth/login")
def login():
    d = request.get_json()
    user = User.query.filter_by(email=d.get("email")).first()
    if not user or not check_password_hash(user.password_hash, d.get("password", "")):
        return err("invalid credentials", 401)
    token = create_access_token(identity=user.id)
    return ok({"token": token, "user": user.to_dict()})


# ── Restaurants ───────────────────────────────────────────
@api.get("/restaurants")
def list_restaurants():
    restaurants = Restaurant.query.filter_by(is_open=True).all()
    return ok([r.to_dict() for r in restaurants])


@api.post("/restaurants")
@jwt_required()
def create_restaurant():
    d = request.get_json()
    r = Restaurant(
        name=d["name"],
        cuisine_type=d.get("cuisine_type"),
        delivery_radius_km=d.get("delivery_radius_km", 5.0),
    )
    db.session.add(r)
    db.session.commit()
    return ok(r.to_dict(), 201)


@api.get("/restaurants/<rid>/menu")
def get_menu(rid):
    items = MenuItem.query.filter_by(restaurant_id=rid, available=True).all()
    return ok([i.to_dict() for i in items])


@api.post("/restaurants/<rid>/menu")
@jwt_required()
def add_menu_item(rid):
    d = request.get_json()
    item = MenuItem(
        restaurant_id=rid,
        name=d["name"],
        price=d["price"],
        available=d.get("available", True),
    )
    db.session.add(item)
    db.session.commit()
    return ok(item.to_dict(), 201)


# ── Orders ────────────────────────────────────────────────
@api.post("/orders")
@jwt_required()
def place_order():
    customer_id = get_jwt_identity()
    d = request.get_json()
    items_data = d.get("items", [])
    if not items_data:
        return err("order must have at least one item")

    order = Order(customer_id=customer_id, restaurant_id=d["restaurant_id"])
    db.session.add(order)
    db.session.flush()  # get order.id before commit

    total = 0
    for item_d in items_data:
        menu_item = MenuItem.query.get(item_d["menu_item_id"])
        if not menu_item or not menu_item.available:
            return err(f"item {item_d['menu_item_id']} not available")
        qty = item_d.get("quantity", 1)
        oi = OrderItem(
            order_id=order.id,
            menu_item_id=menu_item.id,
            quantity=qty,
            unit_price=menu_item.price,
        )
        db.session.add(oi)
        total += float(menu_item.price) * qty

    order.total = total
    # Create a delivery record immediately (unassigned)
    delivery = Delivery(order_id=order.id)
    db.session.add(delivery)
    db.session.commit()
    
    # Trigger Background Task
    user = User.query.get(customer_id)
    notify_order_placed.delay(order.id, user.email)

    return ok(order.to_dict(), 201)


@api.get("/orders/<oid>")
@jwt_required()
def get_order(oid):
    order = Order.query.get_or_404(oid)
    return ok(order.to_dict())


@api.get("/orders")
@jwt_required()
def my_orders():
    customer_id = get_jwt_identity()
    orders = Order.query.filter_by(customer_id=customer_id).order_by(Order.placed_at.desc()).all()
    return ok([o.to_dict() for o in orders])


@api.patch("/orders/<oid>/status")
@jwt_required()
def update_order_status(oid):
    order = Order.query.get_or_404(oid)
    d = request.get_json()
    order.status = d["status"]
    db.session.commit()
    # Trigger Background Task
    notify_status_change.delay(order.id, order.status, order.customer.email)
    return ok(order.to_dict())


# ── Deliveries ────────────────────────────────────────────
@api.get("/deliveries/available")
@jwt_required()
def available_deliveries():
    deliveries = Delivery.query.filter_by(status="unassigned").all()
    return ok([d.to_dict() for d in deliveries])


@api.patch("/deliveries/<did>/assign")
@jwt_required()
def assign_delivery(did):
    driver_id = get_jwt_identity()
    delivery = Delivery.query.get_or_404(did)
    if delivery.status != "unassigned":
        return err("delivery already assigned")
    delivery.driver_id = driver_id
    delivery.status = "assigned"
    delivery.order.status = "delivering"
    db.session.commit()
    return ok(delivery.to_dict())


@api.patch("/deliveries/<did>/pickup")
@jwt_required()
def pickup_delivery(did):
    delivery = Delivery.query.get_or_404(did)
    delivery.status = "picked_up"
    delivery.picked_up_at = datetime.now(timezone.utc)
    db.session.commit()
    return ok(delivery.to_dict())


@api.patch("/deliveries/<did>/complete")
@jwt_required()
def complete_delivery(did):
    delivery = Delivery.query.get_or_404(did)
    delivery.status = "delivered"
    delivery.delivered_at = datetime.now(timezone.utc)
    delivery.order.status = "delivered"
    db.session.commit()
    return ok(delivery.to_dict())
