from datetime import date
from pathlib import Path
import json

import mock_desk_ai
from .triage import triage_complaint, cosine_similarity
from .schemas import ComplaintCreateRequest

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    status,
    Query,
    BackgroundTasks,
    UploadFile,
    File,
)
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

from fastapi import FastAPI, Depends, HTTPException, status, Query, BackgroundTasks
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import func
from sqlalchemy.orm import Session
import uvicorn

from .database import get_db
from .models import User, Order, OrderItem, Product, Parlour, Complaint
from .security import verify_password, create_access_token
from .deps import get_current_user, require_roles
from .config import NOTIFY_LOG, UPLOAD_DIR


VALID_PICKUP_SLOTS = {"09:00", "11:00", "13:00", "16:00", "18:00"}
def check_document_access(parlour_id: int, current_user: User, db: Session):
    # Step 1: Check the user's role first
    if current_user.role not in ("parlour_manager", "admin"):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to access documents"
        )

    # Step 2: Check whether the parlour exists
    parlour = db.query(Parlour).filter(Parlour.id == parlour_id).first()

    if parlour is None:
        raise HTTPException(
            status_code=404,
            detail="Parlour not found"
        )

    # Step 3: Check whether the manager owns this parlour
    if (
        current_user.role == "parlour_manager"
        and current_user.parlour_id != parlour_id
    ):
        raise HTTPException(
            status_code=403,
            detail="You cannot access documents for this parlour"
        )

    return parlour


class OrderItemRequest(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(ge=1, le=5)


class OrderCreateRequest(BaseModel):
    parlour_id: int = Field(gt=0)
    pickup_slot: str
    items: list[OrderItemRequest] = Field(min_length=1, max_length=6)

    @field_validator("pickup_slot")
    @classmethod
    def validate_pickup_slot(cls, value):
        if value not in VALID_PICKUP_SLOTS:
            raise ValueError("Invalid pickup slot")
        return value

    @model_validator(mode="after")
    def validate_unique_products(self):
        product_ids = [item.product_id for item in self.items]

        if len(product_ids) != len(set(product_ids)):
            raise ValueError("Duplicate product_id is not allowed")

        return self
class OrderStatusUpdateRequest(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def validate_status(cls, value):
        allowed_statuses = {
            "accepted",
            "preparing",
            "ready",
            "collected",
            "cancelled"
        }

        if value not in allowed_statuses:
            raise ValueError("Invalid order status")

        return value


app = FastAPI(
    title="Amul Parlour Pre-Order Desk",
    description="API for managing parlour pre-orders and complaints",
    version="1.0.0"
)
# Get the project and client folder paths
SERVER_DIR = Path(__file__).resolve().parent.parent
CLIENT_DIR = SERVER_DIR.parent / "client"

# Serve frontend files from the client folder
app.mount(
    "/static",
    StaticFiles(directory=CLIENT_DIR),
    name="static"
)

@app.get("/login", include_in_schema=False)
def login_page():
    return FileResponse(CLIENT_DIR / "index.html")


@app.get("/console/", include_in_schema=False)
def console_page():
    return FileResponse(CLIENT_DIR / "index.html")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5500",
        "http://127.0.0.1:5500"
    ],
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE"
    ],
    allow_headers=[
        "Authorization",
        "Content-Type"
    ]
)

def send_ready_notification(order_id: int, customer_email: str):
    with open(NOTIFY_LOG, "a", encoding="utf-8") as file:
        file.write(
            f"ORDER {order_id} READY notify {customer_email}\n"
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

# ==========================================
# CREATE ORDER - POST /orders
# ==========================================

@app.post("/orders", status_code=status.HTTP_201_CREATED)
def create_order(
    order_data: OrderCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("customer")),
):
    try:
        # 1. Check whether the parlour exists.
        parlour = db.query(Parlour).filter(
            Parlour.id == order_data.parlour_id
        ).first()

        if not parlour:
            raise HTTPException(
                status_code=404,
                detail="Parlour not found"
            )

        # 2. Validate every product before changing any stock.
        validated_items = []

        for item in order_data.items:
            product = db.query(Product).filter(
                Product.id == item.product_id
            ).first()

            if not product:
                raise HTTPException(
                    status_code=404,
                    detail=f"Product {item.product_id} not found"
                )

            if product.parlour_id != order_data.parlour_id:
                raise HTTPException(
                    status_code=400,
                    detail="Product does not belong to this parlour"
                )

            if item.quantity > product.stock:
                raise HTTPException(
                    status_code=409,
                    detail=f"Insufficient stock for product {product.id}"
                )

            validated_items.append((product, item.quantity))

        # 3. Calculate total using database prices.
        total_inr = sum(
            product.price_inr * quantity
            for product, quantity in validated_items
        )

        # 4. Create the order.
        new_order = Order(
            customer_id=current_user.id,
            parlour_id=order_data.parlour_id,
            pickup_slot=order_data.pickup_slot,
            status="placed",
            placed_on=date.today(),
            total_inr=total_inr,
        )

        db.add(new_order)
        db.flush()

        # 5. Create order items and deduct stock.
        response_items = []

        for product, quantity in validated_items:
            order_item = OrderItem(
                order_id=new_order.id,
                product_id=product.id,
                quantity=quantity,
                unit_price_inr=product.price_inr,
            )

            db.add(order_item)
            product.stock -= quantity

            response_items.append({
                "product_id": product.id,
                "name": product.name,
                "quantity": quantity,
                "unit_price_inr": product.price_inr,
            })

        # 6. Save everything in one transaction.
        db.commit()
        db.refresh(new_order)

        # 7. Return items sorted by product ID.
        response_items.sort(key=lambda item: item["product_id"])

        return {
            "id": new_order.id,
            "customer_id": new_order.customer_id,
            "parlour_id": new_order.parlour_id,
            "pickup_slot": new_order.pickup_slot,
            "status": new_order.status,
            "placed_on": new_order.placed_on.isoformat(),
            "total_inr": new_order.total_inr,
            "items": response_items,
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise

# ==========================================
# GET ALL ORDERS - GET /orders
# ==========================================

@app.get("/orders")
def get_orders(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = 20,
    skip: int = 0,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Validate pagination values.
    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=422,
            detail="Limit must be between 1 and 100"
        )

    if skip < 0:
        raise HTTPException(
            status_code=422,
            detail="Skip cannot be negative"
        )

    # Start with all orders.
    query = db.query(Order)

    # Customers can see only their own orders.
    if current_user.role == "customer":
        query = query.filter(
            Order.customer_id == current_user.id
        )

    # Managers can see orders from their own parlour.
    elif current_user.role == "parlour_manager":
        query = query.filter(
            Order.parlour_id == current_user.parlour_id
        )

    # Admins can see all orders.

    # Filter by exact status when provided.
    # Ignore an empty status parameter.
    
    if status_filter is not None:
        status_filter = status_filter.strip()

        if status_filter:
            query = query.filter(
                Order.status == status_filter
            )

    # Count matching orders before pagination.
  
    total_orders = query.count()

    # Newest orders first, then apply pagination.
    orders = (
        query
        .order_by(Order.id.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    return {
        "total_orders": total_orders,
        "limit": limit,
        "skip": skip,
        "orders": [
            {
                "id": order.id,
                "customer_id": order.customer_id,
                "parlour_id": order.parlour_id,
                "status": order.status,
                "total_inr": order.total_inr,
                "pickup_slot": order.pickup_slot,
                "placed_on": order.placed_on.isoformat()
            }
            for order in orders
        ]
    }


# GET ORDER DETAILS - GET /orders/{order_id}
# ==========================================
@app.get("/orders/{order_id}")
def get_order_details(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Find the requested order.
    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    # Return 404 if the order does not exist.
    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    # Customers can view only their own orders.
    # Return 404 to avoid revealing another customer's order.
    if (
        current_user.role == "customer"
        and order.customer_id != current_user.id
    ):
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    # Managers can view only orders from their own parlour.
    if (
        current_user.role == "parlour_manager"
        and order.parlour_id != current_user.parlour_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    # Admins can view every order.

    # Sort order items by product ID.
    order_items = sorted(
        order.items,
        key=lambda item: item.product_id
    )

    # Return complete order details.
    return {
        "id": order.id,
        "customer_id": order.customer_id,
        "parlour_id": order.parlour_id,
        "pickup_slot": order.pickup_slot,
        "status": order.status,
        "placed_on": order.placed_on.isoformat(),
        "total_inr": order.total_inr,
        "items": [
            {
                "product_id": item.product_id,
                "name": item.product.name,
                "quantity": item.quantity,
                "unit_price_inr": item.unit_price_inr
            }
            for item in order_items
        ]
    }

    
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
    # if current_user.role == "customer" and order.customer_id != current_user.id:
    #     raise HTTPException(
    #         status_code=status.HTTP_403_FORBIDDEN,
    #         detail="You cannot view another customer's order"
    #     )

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
  
# UPDATE ORDER STATUS - PATCH /orders/{order_id}/status
# =====================================================
@app.patch("/orders/{order_id}/status")
def update_order_status(
    order_id: int,
    status_data: OrderStatusUpdateRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    new_status = status_data.status

    # 1. Find the order.
    order = db.query(Order).filter(
        Order.id == order_id
    ).first()

    # Missing order returns 404.
    if not order:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    # 2. Customer cannot access another customer's order.
    if (
        current_user.role == "customer"
        and order.customer_id != current_user.id
    ):
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    # 3. Customers can only request cancellation.
    if (
        current_user.role == "customer"
        and new_status != "cancelled"
    ):
        raise HTTPException(
            status_code=403,
            detail="Customers can only cancel orders"
        )

    # 4. Manager can update only their own parlour's orders.
    if (
        current_user.role == "parlour_manager"
        and order.parlour_id != current_user.parlour_id
    ):
        raise HTTPException(
            status_code=403,
            detail="You cannot update orders from another parlour"
        )

    # 5. Customer can cancel only an order with placed status.
    if (
        current_user.role == "customer"
        and new_status == "cancelled"
        and order.status != "placed"
    ):
        raise HTTPException(
            status_code=409,
            detail="Only placed orders can be cancelled by customers"
        )

    # 6. Define allowed status transitions.
    allowed_transitions = {
        "placed": ["accepted", "cancelled"],
        "accepted": ["preparing", "cancelled"],
        "preparing": ["ready"],
        "ready": ["collected"],
        "collected": [],
        "cancelled": []
    }

    old_status = order.status

    # 7. Check whether the transition is allowed.
    if new_status not in allowed_transitions.get(old_status, []):
        raise HTTPException(
            status_code=409,
            detail=f"Cannot change status from {old_status} to {new_status}"
        )

    # 8. Restore product stock when an order is cancelled.
    if new_status == "cancelled":
        for item in order.items:
            product = db.query(Product).filter(
                Product.id == item.product_id
            ).first()

            if product:
                product.stock += item.quantity

    # 9. Update order status.
    order.status = new_status

    if new_status == "ready":
        background_tasks.add_task(
            send_ready_notification,
            order.id,
            order.customer.email
        )

    try:
        db.commit()
        db.refresh(order)
    except Exception:
        db.rollback()
        raise
    # 11. Return the same response structure as POST /orders.
    response_items = sorted(
        order.items,
        key=lambda item: item.product_id
    )

    return {
        "id": order.id,
        "customer_id": order.customer_id,
        "parlour_id": order.parlour_id,
        "pickup_slot": order.pickup_slot,
        "status": order.status,
        "placed_on": order.placed_on.isoformat(),
        "total_inr": order.total_inr,
        "items": [
            {
                "product_id": item.product_id,
                "name": item.product.name,
                "quantity": item.quantity,
                "unit_price_inr": item.unit_price_inr
            }
            for item in response_items
        ]
    }

# =====================================================
# ADMIN ANALYTICS - GET /admin/analytics/parlours
# =====================================================

@app.get("/admin/analytics/parlours")
def get_parlour_analytics(
    current_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db)
):
    results = (
        db.query(
            Parlour.id.label("parlour_id"),
            Parlour.name.label("name"),
            func.count(Order.id).label("completed_orders"),
            func.coalesce(func.sum(Order.total_inr), 0).label(
                "completed_revenue_inr"
            ),
            func.avg(Order.total_inr).label("avg_order_value_inr")
        )
        .outerjoin(
            Order,
            (Order.parlour_id == Parlour.id)
            & (Order.status == "collected")
        )
        .group_by(Parlour.id, Parlour.name)
        .order_by(
            func.coalesce(func.sum(Order.total_inr), 0).desc(),
            Parlour.id.asc()
        )
        .all()
    )

    return [
        {
            "parlour_id": row.parlour_id,
            "name": row.name,
            "completed_orders": row.completed_orders,
            "completed_revenue_inr": row.completed_revenue_inr,
            "avg_order_value_inr": (
                round(row.avg_order_value_inr, 1)
                if row.avg_order_value_inr is not None
                else None
            )
        }
        for row in results
    ]

@app.post("/parlours/{parlour_id}/documents", status_code=201)
async def upload_parlour_document(
    parlour_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Check document access permissions
    check_document_access(parlour_id, current_user, db)

    # Keep only the final filename component
    safe_name = Path(file.filename.replace("\\", "/")).name

    if not safe_name or safe_name in {".", ".."}:
        raise HTTPException(
            status_code=400,
            detail="Invalid filename"
        )

    # Create the parlour-specific upload directory
    parlour_dir = Path(UPLOAD_DIR) / f"parlour_{parlour_id}"
    parlour_dir.mkdir(parents=True, exist_ok=True)

    # Read and save the uploaded file
    contents = await file.read()
    destination = parlour_dir / safe_name
    destination.write_bytes(contents)

    return {
        "filename": safe_name,
        "size": len(contents)
    }

@app.get("/parlours/{parlour_id}/documents/{name}")
def download_parlour_document(
    parlour_id: int,
    name: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Check document access permissions
    check_document_access(parlour_id, current_user, db)

    # Prevent directory traversal
    safe_name = Path(name.replace("\\", "/")).name

    if not safe_name or safe_name in {".", ".."} or safe_name != name:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    # Find the requested document
    destination = (
        Path(UPLOAD_DIR) / f"parlour_{parlour_id}" / safe_name
    )

    if not destination.is_file():
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    # Return the document as a downloadable file
    return FileResponse(
        path=destination,
        filename=safe_name
    )


@app.post("/complaints", status_code=201)
def create_complaint(
    complaint_data: ComplaintCreateRequest,
    current_user: User = Depends(
        require_roles("customer")
    ),
    db: Session = Depends(get_db)
):
    # Check whether the requested parlour exists.
    parlour = db.query(Parlour).filter(
        Parlour.id == complaint_data.parlour_id
    ).first()

    if parlour is None:
        raise HTTPException(
            status_code=404,
            detail="Parlour not found"
        )

    # Run offline AI complaint triage.
    triage_result = triage_complaint(
        complaint_data.text
    )

    # Generate the complaint embedding.
    embedding = mock_desk_ai.mock_embed(
        complaint_data.text
    )

    # Create the complaint database record.
    new_complaint = Complaint(
        customer_id=current_user.id,
        parlour_id=complaint_data.parlour_id,
        text=complaint_data.text,
        true_category=None,
        true_priority=None,
        created_on=date.today(),
        category=triage_result["category"],
        priority=triage_result["priority"],
        sentiment=triage_result["sentiment"],
        summary=triage_result["summary"],
        needs_review=triage_result["needs_review"],
        embedding=json.dumps(embedding)
    )

    db.add(new_complaint)
    db.commit()
    db.refresh(new_complaint)

    return {
        "id": new_complaint.id,
        "parlour_id": new_complaint.parlour_id,
        "text": new_complaint.text,
        "category": new_complaint.category,
        "priority": new_complaint.priority,
        "sentiment": new_complaint.sentiment,
        "summary": new_complaint.summary,
        "needs_review": new_complaint.needs_review
    }


@app.get("/complaints")
def get_complaints(
    priority: str = Query(
        default=None,
        pattern="^(P1|P2|P3)$"
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Only managers and admins can view complaints.
    if current_user.role not in ["parlour_manager", "admin"]:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to view complaints"
        )

    query = db.query(Complaint)

    # Managers can view complaints from their own parlour only.
    if current_user.role == "parlour_manager":
        query = query.filter(
            Complaint.parlour_id == current_user.parlour_id
        )

    # Apply optional priority filter.
    if priority is not None:
        query = query.filter(
            Complaint.priority == priority
        )

    complaints = query.order_by(
        Complaint.id.asc()
    ).all()

    return [
        {
            "id": item.id,
            "customer_id": item.customer_id,
            "parlour_id": item.parlour_id,
            "text": item.text,
            "category": item.category,
            "priority": item.priority,
            "sentiment": item.sentiment,
            "summary": item.summary,
            "needs_review": item.needs_review,
            "created_on": item.created_on.isoformat()
        }
        for item in complaints
    ]


@app.get("/complaints/similar")
def find_similar_complaints(
    q: str = Query(..., min_length=3),
    k: int = Query(default=3, ge=1, le=10),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Only managers and admins can search complaints.
    if current_user.role not in ["parlour_manager", "admin"]:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to search complaints"
        )

    # Build the complaint query.
    query = db.query(Complaint)

    # Managers can search only their own parlour.
    if current_user.role == "parlour_manager":
        query = query.filter(
            Complaint.parlour_id == current_user.parlour_id
        )

    complaints = query.all()

    # Generate an embedding only for the search text.
    query_embedding = mock_desk_ai.mock_embed(q)

    results = []

    for complaint in complaints:
        # Read the previously stored embedding.
        stored_embedding = json.loads(complaint.embedding)

        # Calculate cosine similarity.
        score = cosine_similarity(
            query_embedding,
            stored_embedding
        )

        results.append({
            "id": complaint.id,
            "score": round(score, 6),
            "text": complaint.text
        })

    # Sort by score descending, then complaint ID ascending.
    results.sort(
        key=lambda item: (-item["score"], item["id"])
    )

    return results[:k]





    
if __name__ == "__main__":
    uvicorn.run("app.main:app",host="127.0.0.1",port=8000,reload=True)


