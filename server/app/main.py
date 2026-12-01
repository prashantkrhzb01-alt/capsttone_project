from .deps import get_current_user, require_roles
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
import uvicorn

from .database import get_db
from .models import User, Order, OrderItem
from sqlalchemy.orm import Session
from .security import verify_password, create_access_token


app = FastAPI(
    title="Amul Parlour Pre-Order Desk",
    description="API for managing parlour pre-orders and complaints",
    version="1.0.0"
)


@app.get("/")
def home():
    return {
        "message": "Welcome to Amul Parlour Pre-Order Desk API",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }


# User login API
@app.post("/auth/login")
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    # Find user by email
    user = db.query(User).filter(
        User.email == form_data.username.lower()
    ).first()

    # Verify email and password
    if not user or not verify_password(
        form_data.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # Generate JWT access token
    access_token = create_access_token(
        {
            "sub": str(user.id),
            "role": user.role
        }
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "role": user.role,
            "parlour_id": user.parlour_id
        }
    }

@app.get("/users/me")
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    return {
        "message": "Authentication successful",
        "user": {
            "id": current_user.id,
            "full_name": current_user.full_name,
            "email": current_user.email,
            "role": current_user.role,
            "parlour_id": current_user.parlour_id
        }
    }


@app.get("/admin/dashboard")
def admin_dashboard(
    current_user: User = Depends(require_roles("admin"))
):
    return {
        "message": "Welcome to Admin Dashboard",
        "admin": current_user.full_name,
        "role": current_user.role,
        "permissions": [
            "Manage all parlours",
            "Manage all users",
            "Manage all products",
            "Manage all orders",
            "Manage all complaints"
        ]
    }

@app.get("/manager/dashboard")
def manager_dashboard(
    current_user: User = Depends(
        require_roles("parlour_manager")
    )
):
    return {
        "message": "Welcome to Parlour Manager Dashboard",
        "manager": current_user.full_name,
        "role": current_user.role,
        "parlour_id": current_user.parlour_id
    }

@app.get("/customer/dashboard")
def customer_dashboard(
    current_user: User = Depends(
        require_roles("customer")
    )
):
    return {
        "message": "Welcome to Customer Dashboard",
        "customer": current_user.full_name,
        "email": current_user.email,
        "role": current_user.role
    }

@app.get("/orders")
def get_orders(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(Order)

    if current_user.role == "customer":
        query = query.filter(
            Order.customer_id == current_user.id
        )

    elif current_user.role == "parlour_manager":
        query = query.filter(
            Order.parlour_id == current_user.parlour_id
        )

    orders = query.all()

    return {
        "total_orders": len(orders),
        "orders": [
            {
                "id": order.id,
                "customer_id": order.customer_id,
                "parlour_id": order.parlour_id,
                "status": order.status,
                "total_inr": order.total_inr,
                "pickup_slot": order.pickup_slot,
                "placed_on": order.placed_on
            }
            for order in orders
        ]
    }


@app.get("/orders/{order_id}")
def get_order_details(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found"
        )

    
@app.get("/orders/{order_id}/items")
def get_order_items(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Find the order
    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found"
        )

    # Check customer ownership
    if current_user.role == "customer" and order.customer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot view another customer's order items"
        )

    # Check manager parlour ownership
    if current_user.role == "parlour_manager" and order.parlour_id != current_user.parlour_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot view items from another parlour's order"
        )

    # Get all items belonging to this order
    items = db.query(OrderItem).filter(
        OrderItem.order_id == order_id
    ).all()

    # Calculate total item amount
    total_items_amount = sum(
        item.quantity * item.unit_price_inr
        for item in items
    )

    return {
        "order_id": order.id,
        "total_items": len(items),
        "total_items_amount_inr": total_items_amount,
        "items": [
            {
                "product_id": item.product_id,
                "product_name": item.product.name,
                "quantity": item.quantity,
                "unit_price_inr": item.unit_price_inr,
                "item_total_inr": item.quantity * item.unit_price_inr
            }
            for item in items
        ]
    }


    # Customers can view only their own orders
    if current_user.role == "customer" and order.customer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot view another customer's order"
        )

    # Managers can view only orders from their parlour
    if current_user.role == "parlour_manager" and order.parlour_id != current_user.parlour_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot view orders from another parlour"
        )

    return {
        "id": order.id,
        "customer_id": order.customer_id,
        "parlour_id": order.parlour_id,
        "status": order.status,
        "total_inr": order.total_inr,
        "pickup_slot": order.pickup_slot,
        "placed_on": order.placed_on
    }


@app.patch("/orders/{order_id}/cancel")
def cancel_order(
    order_id: int,
    current_user: User = Depends(require_roles("customer")),
    db: Session = Depends(get_db)
):
    # Find the order
    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    # Check whether the order exists
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found"
        )

    # Check order ownership
    if order.customer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot cancel another customer's order"
        )

    # Prevent cancellation of completed or cancelled orders
    if order.status in ["completed", "cancelled"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This order cannot be cancelled"
        )

    # Update order status
  

@app.patch("/orders/{order_id}/status")
def update_order_status(
    order_id: int,
    new_status: str,
    current_user: User = Depends(require_roles("parlour_manager")),
    db: Session = Depends(get_db)
):
    # Find the order
    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found"
        )

    # Check parlour ownership
    if order.parlour_id != current_user.parlour_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot update orders from another parlour"
        )

    # Define allowed status transitions
    allowed_transitions = {
        "pending": ["confirmed"],
        "confirmed": ["ready"],
        "ready": ["completed"],
        "completed": [],
        "cancelled": []
    }

    # Save the previous status BEFORE updating
    old_status = order.status

    # Check whether the transition is allowed
    if new_status not in allowed_transitions.get(old_status, []):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot change order status from {old_status} to {new_status}"
        )

    # Update status
    order.status = new_status
    db.commit()
    db.refresh(order)

    return {
        "message": "Order status updated successfully",
        "order_id": order.id,
        "old_status": old_status,
        "status": order.status
    }



    
if __name__ == "__main__":
    uvicorn.run("app.main:app",host="127.0.0.1",port=8000,reload=True)


