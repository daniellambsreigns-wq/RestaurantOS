import os
from datetime import datetime, time
from sqlalchemy import create_engine, event, ForeignKey, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

URL = os.getenv("DATABASE_URL", "sqlite:///./restaurantos.db")
engine = create_engine(URL, connect_args={"check_same_thread": False} if URL.startswith("sqlite") else {})
if URL.startswith("sqlite"):  # serialise transactions; SQLite has no FOR UPDATE
    @event.listens_for(engine, "connect")
    def _connect(conn, _): conn.isolation_level = None
    @event.listens_for(engine, "begin")
    def _begin(conn): conn.exec_driver_sql("BEGIN IMMEDIATE")
Session = sessionmaker(engine)

class Base(DeclarativeBase): pass

class Restaurant(Base):
    __tablename__ = "restaurants"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    slug: Mapped[str] = mapped_column(unique=True)
    opens: Mapped[time] = mapped_column(default=time(9))
    closes: Mapped[time] = mapped_column(default=time(22))
    duration_min: Mapped[int] = mapped_column(default=90)
    max_party: Mapped[int] = mapped_column(default=12)

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    role: Mapped[str]  # owner | manager | receptionist
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"), index=True)

class Table(Base):
    __tablename__ = "dining_tables"
    __table_args__ = (UniqueConstraint("restaurant_id", "name"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"), index=True)
    name: Mapped[str]
    capacity: Mapped[int]

class Reservation(Base):
    __tablename__ = "reservations"
    id: Mapped[int] = mapped_column(primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"), index=True)
    table_id: Mapped[int | None] = mapped_column(ForeignKey("dining_tables.id"), index=True)
    ref: Mapped[str] = mapped_column(unique=True)
    name: Mapped[str]
    phone: Mapped[str]
    email: Mapped[str]
    notes: Mapped[str] = mapped_column(default="")
    guests: Mapped[int]
    starts: Mapped[datetime] = mapped_column(index=True)
    ends: Mapped[datetime]
    status: Mapped[str] = mapped_column(default="pending")

class Profile(Base):
    __tablename__ = "restaurant_profiles"
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"), primary_key=True)
    location: Mapped[str] = mapped_column(default="")
    closed_days: Mapped[str] = mapped_column(default="")  # weekday digits, 0 = Monday

class Account(Base):
    __tablename__ = "restaurant_accounts"
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurants.id"), primary_key=True)
    paid_until: Mapped[str] = mapped_column(default="")
    suspended: Mapped[bool] = mapped_column(default=False)
