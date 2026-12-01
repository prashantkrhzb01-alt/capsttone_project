
from sqlalchemy import CheckConstraint, Column,Integer,String,Date,Boolean,Text,ForeignKey

from sqlalchemy.orm import relationship

from .database import Base


# 1. PARLOURS TABLE
class Parlour(Base):
    __tablename__ = "parlours"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    city = Column(String(100), nullable=False)

    # One parlour can have many products and orders.
    products = relationship("Product", back_populates="parlour")
    orders = relationship("Order", back_populates="parlour")
    users = relationship("User", back_populates="parlour")
    complaints = relationship("Complaint", back_populates="parlour")


# 2. USERS TABLE
class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(150), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    role = Column(String(30), nullable=False)
    parlour_id = Column(Integer, ForeignKey("parlours.id"), nullable=True)
    hashed_password = Column(String(255), nullable=False)

    __table_args__ = (
        CheckConstraint(
            "role IN ('customer', 'parlour_manager', 'admin')",
            name="ck_users_role",
        ),
    )

    # One user can place many orders.
    parlour = relationship("Parlour", back_populates="users")
    orders = relationship("Order", back_populates="customer")
    complaints = relationship("Complaint", back_populates="customer")


# 3. PRODUCTS TABLE
class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    parlour_id = Column(
        Integer,
        ForeignKey("parlours.id"),
        nullable=False,
    )
    name = Column(String(150), nullable=False)
    category = Column(String(50), nullable=False)
    price_inr = Column(Integer, nullable=False)
    stock = Column(Integer, nullable=False)

    __table_args__ = (
        CheckConstraint("price_inr > 0", name="ck_products_price_pos"),
        CheckConstraint("stock >= 0", name="ck_products_stock_nonnegative"),
    )

    parlour = relationship("Parlour", back_populates="products")
    order_items = relationship("OrderItem", back_populates="product")


# 4. ORDERS TABLE
class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
    )
    parlour_id = Column(
        Integer,
        ForeignKey("parlours.id"),
        nullable=False,
    )
    pickup_slot = Column(String(20), nullable=False)
    status = Column(String(30), nullable=False)
    placed_on = Column(Date, nullable=False)
    total_inr = Column(Integer, nullable=False)

    customer = relationship("User", back_populates="orders")
    parlour = relationship("Parlour", back_populates="orders")
    items = relationship(
        "OrderItem",
        back_populates="order",
        cascade="all, delete-orphan",
    )


# 5. ORDER ITEMS TABLE
class OrderItem(Base):
    __tablename__ = "order_items"

    # Composite primary key: both columns together identify a row.
    order_id = Column(
        Integer,
        ForeignKey("orders.id"),
        primary_key=True,
    )
    product_id = Column(
        Integer,
        ForeignKey("products.id"),
        primary_key=True,
    )
    quantity = Column(Integer, nullable=False)
    unit_price_inr = Column(Integer, nullable=False)

    order = relationship("Order", back_populates="items")
    product = relationship("Product", back_populates="order_items")


# 6. COMPLAINTS TABLE
class Complaint(Base):
    __tablename__ = "complaints"

    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
    )
    parlour_id = Column(
        Integer,
        ForeignKey("parlours.id"),
        nullable=False,
    )
    text = Column(Text, nullable=False)
    true_category = Column(String(30), nullable=True)
    true_priority = Column(String(10), nullable=True)
    created_on = Column(Date, nullable=False)

    # AI triage results
    category = Column(String(30), nullable=False, default="other")
    priority = Column(String(10), nullable=False, default="P3")
    sentiment = Column(String(20), nullable=False, default="neutral")
    summary = Column(Text, nullable=False, default="")
    needs_review = Column(Boolean, nullable=False, default=False)

    # Stores a JSON list of embedding numbers as text.
    embedding = Column(Text, nullable=False, default="[]")

    customer = relationship("User", back_populates="complaints")
    parlour = relationship("Parlour", back_populates="complaints")

