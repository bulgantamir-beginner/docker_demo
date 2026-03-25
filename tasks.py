import os
from celery import Celery

celery = Celery(__name__, broker=os.getenv("REDIS_URL", "redis://redis:6379/0"))


@celery.task
def notify_order_placed(order_id, customer_email):
    """Send confirmation when an order is placed."""
    print(f"[notify] Order {order_id} placed - notifying {customer_email}")
    # Plug in SendGrid / Twilio / Firebase here
    
    
@celery.task
def notify_status_change(order_id, new_status, customer_email):
    """Notify the customer whenever their order status changes."""
    print(f"[notify] Order {order_id} is now '{new_status}' - notifying {customer_email}")