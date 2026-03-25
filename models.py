import uuid
from datetime import datetime, timezone
from extensions import db


def new_uuid():
    return str(uuid.uuid4())


#--Users--
class User(db.Model):
    __tablename__ = "users"
    
    id = db.Column(db.String, primary_key=True, default=new_uuid)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    # role: customer | restaurant_owner | driver
    role = db.Column(db.String(20), nullable=False, default="customer")
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    
    orders = db.relationship("Order", foreign_keys="Order.customer_id", backref="customer", lazy=True)
    deliveries = db.relationship("Delivery", backref="driver", lazy=True)
    
    def to_dict(self):
        return {"id": self.id, "email": self.email, "role": self.role}
    
    
#--Restaurants--
class Restaurant(db.Model):
    __tablename__ = "restaurants"
    
    id = db.Column(db.String, primary_key=True, default=new_uuid)
    name = db.Column(db.String(120), nullable=False)
    cuisine_type = db.Column(db.String(60))
    is_open = db.Column(db.Boolean, default=True)
    delivery_radius_km = db.Column(db.Float, default=5.0)

    menu_items = db.relationship("MenuItem", backref="restaurant", lazy=True, cascade="all, delete-orphan")
    orders = db.relationship("Order", backref="restaurant", lazy=True)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "cuisine_type": self.cuisine_type,
            "is_open": self.is_open,
            "delivery_radius_km": self.delivery_radius_km,
        }
        

#--Menu Items--
class MenuItem(db.Model):
    __tablename__ = "menu_items"

    id = db.Column(db.String, primary_key=True, default=new_uuid)
    restaurant_id = db.Column(db.String, db.ForeignKey("restaurants.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    available = db.Column(db.Boolean, default=True)

    def to_dict(self):
        return {
            "id": self.id,
            "restaurant_id": self.restaurant_id,
            "name": self.name,
            "price": float(self.price),
            "available": self.available,
        }


#--Orders--
class Order(db.Model):
    __tablename__ = "orders"

    id = db.Column(db.String, primary_key=True, default=new_uuid)
    customer_id = db.Column(db.String, db.ForeignKey("users.id"), nullable=False)
    restaurant_id = db.Column(db.String, db.ForeignKey("restaurants.id"), nullable=False)
    # status: pending | confirmed | preparing | ready | delivering | delivered | cancelled
    status = db.Column(db.String(20), default="pending")
    total = db.Column(db.Numeric(10, 2), default=0)
    placed_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    items = db.relationship("OrderItem", backref="order", lazy=True, cascade="all, delete-orphan")
    delivery = db.relationship("Delivery", backref="order", uselist=False, lazy=True)
    
    def to_dict(self):
        return {
            "id": self.id,
            "customer_id": self.customer_id,
            "restaurant_id": self.restaurant_id,
            "status": self.status,
            "total": float(self.total),
            "placed_at": self.placed_at.isoformat(),
            "items": [i.to_dict() for i in self.items],
        }
        
        
#--Order Items--
class OrderItem(db.Model):
    __tablename__ = "order_items"
    
    id = db.Column(db.String, primary_key=True, default=new_uuid)
    order_id = db.Column(db.String, db.ForeignKey("orders.id"), nullable=False)
    menu_item_id = db.Column(db.String, db.ForeignKey("menu_items.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)

    menu_item = db.relationship("MenuItem")

    def to_dict(self):
        return {
            "menu_item_id": self.menu_item_id,
            "name": self.menu_item.name if self.menu_item else None,
            "quantity": self.quantity,
            "unit_price": float(self.unit_price),
        }


#--Deliveries--
class Delivery(db.Model):
    __tablename__ = "deliveries"

    id = db.Column(db.String, primary_key=True, default=new_uuid)
    order_id = db.Column(db.String, db.ForeignKey("orders.id"), nullable=False)
    driver_id = db.Column(db.String, db.ForeignKey("users.id"), nullable=True)
    # status: unassigned | assigned | picked_up | delivered
    status = db.Column(db.String(20), default="unassigned")
    picked_up_at = db.Column(db.DateTime, nullable=True)
    delivered_at = db.Column(db.DateTime, nullable=True)

    def to_dict(self):
        return {
            "id": self.id,
            "order_id": self.order_id,
            "driver_id": self.driver_id,
            "status": self.status,
            "picked_up_at": self.picked_up_at.isoformat() if self.picked_up_at else None,
            "delivered_at": self.delivered_at.isoformat() if self.delivered_at else None,
        }