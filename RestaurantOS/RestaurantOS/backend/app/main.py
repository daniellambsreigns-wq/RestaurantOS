import os, secrets
from datetime import datetime, time, timedelta, timezone
import bcrypt, jwt
from fastapi import FastAPI, Depends, Header, HTTPException as Err
from fastapi.security import HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from .db import Base, engine, Session, Restaurant, User, Table, Reservation, Profile, Account

SECRET = os.getenv("JWT_SECRET") or secrets.token_hex(32)
EAT = timezone(timedelta(hours=3))  # Uganda; times are stored as restaurant local time
EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
Base.metadata.create_all(engine)
app = FastAPI(title="RestaurantOS API")

def get_db():
    with Session() as s:
        yield s

def suspended(db, restaurant_id):
    a = db.get(Account, restaurant_id)
    return bool(a and a.suspended)

def current_user(c=Depends(HTTPBearer()), db=Depends(get_db)):
    try:
        uid = int(jwt.decode(c.credentials, SECRET, algorithms=["HS256"])["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise Err(401, "Invalid or expired token")
    user = db.get(User, uid)
    if not user: raise Err(401, "Unknown user")
    if suspended(db, user.restaurant_id): raise Err(403, "This restaurant account is suspended")
    return user

def save(db, *objs):
    try:
        db.add_all(objs); db.commit()
    except IntegrityError:
        db.rollback(); raise Err(409, "Already exists")

def hashed(p): return bcrypt.hashpw(p.encode(), bcrypt.gensalt()).decode()

class Login(BaseModel):
    email: str = Field(pattern=EMAIL)
    password: str = Field(min_length=8, max_length=72)

class Register(Login):
    restaurant_name: str = Field(min_length=2)
    slug: str = Field(pattern=r"^[a-z0-9-]{3,50}$")

class Staff(Login):
    role: str = Field(pattern="^(manager|receptionist)$")

class TableIn(BaseModel):
    name: str = Field(min_length=1)
    capacity: int = Field(ge=1, le=50)

class Booking(BaseModel):
    name: str = Field(min_length=2)
    phone: str = Field(pattern=r"^\+?[0-9 ]{9,16}$")
    email: str = Field(pattern=EMAIL)
    notes: str = Field("", max_length=500)
    guests: int = Field(ge=1)
    starts: datetime

class Approve(BaseModel):
    table_id: int

@app.post("/auth/register", status_code=201)
def register(d: Register, db=Depends(get_db)):
    r = Restaurant(name=d.restaurant_name, slug=d.slug)
    try:
        db.add(r); db.flush()
    except IntegrityError:
        raise Err(409, "That URL is taken")
    save(db, User(email=d.email.lower(), password_hash=hashed(d.password), role="owner", restaurant_id=r.id))
    return {"slug": d.slug}

@app.post("/auth/login")
def login(d: Login, db=Depends(get_db)):
    u = db.scalar(select(User).where(User.email == d.email.lower()))
    if not u or not bcrypt.checkpw(d.password.encode(), u.password_hash.encode()):
        raise Err(401, "Wrong email or password")
    exp = datetime.now(timezone.utc) + timedelta(hours=1)
    return {"access_token": jwt.encode({"sub": str(u.id), "exp": exp}, SECRET, "HS256"), "role": u.role}

@app.post("/staff", status_code=201)
def add_staff(d: Staff, u=Depends(current_user), db=Depends(get_db)):
    if u.role != "owner": raise Err(403, "Owner only")
    save(db, User(email=d.email.lower(), password_hash=hashed(d.password), role=d.role, restaurant_id=u.restaurant_id))
    return {"ok": True}

@app.post("/tables", status_code=201)
def add_table(d: TableIn, u=Depends(current_user), db=Depends(get_db)):
    if u.role == "receptionist": raise Err(403, "Manager or owner only")
    t = Table(restaurant_id=u.restaurant_id, **d.model_dump())
    save(db, t)
    return {"id": t.id, **d.model_dump()}

@app.get("/tables")
def tables(u=Depends(current_user), db=Depends(get_db)):
    q = select(Table).where(Table.restaurant_id == u.restaurant_id)
    return [{"id": t.id, "name": t.name, "capacity": t.capacity} for t in db.scalars(q)]

@app.get("/restaurants")
def discover(db=Depends(get_db)):
    return [{"name": r.name, "slug": r.slug, "opens": r.opens, "closes": r.closes} for r in db.scalars(select(Restaurant)) if not suspended(db, r.id)]

@app.post("/restaurants/{slug}/reservations", status_code=201)
def book(slug: str, d: Booking, db=Depends(get_db)):
    r = db.scalar(select(Restaurant).where(Restaurant.slug == slug))
    if not r or suspended(db, r.id): raise Err(404, "Restaurant not found")
    start = d.starts
    if start.tzinfo: start = start.astimezone(EAT).replace(tzinfo=None)
    end = start + timedelta(minutes=r.duration_min)
    if start <= datetime.now(EAT).replace(tzinfo=None): raise Err(422, "Choose a future time")
    if start.time() < r.opens or end.date() != start.date() or end.time() > r.closes:
        raise Err(422, "Outside opening hours")
    p = db.get(Profile, r.id)
    if p and str(start.weekday()) in p.closed_days: raise Err(422, "The restaurant is closed that day")
    if d.guests > r.max_party: raise Err(422, "Party too large")
    x = Reservation(restaurant_id=r.id, ref=secrets.token_urlsafe(12), ends=end,
                    **{**d.model_dump(), "starts": start})
    save(db, x)
    return {"ref": x.ref, "status": x.status}

@app.get("/bookings/{ref}")
def status(ref: str, db=Depends(get_db)):
    x = db.scalar(select(Reservation).where(Reservation.ref == ref))
    if not x: raise Err(404, "Not found")
    return {"status": x.status, "starts": x.starts, "guests": x.guests}

@app.get("/reservations")
def reservations(status: str | None = None, u=Depends(current_user), db=Depends(get_db)):
    q = select(Reservation).where(Reservation.restaurant_id == u.restaurant_id).order_by(Reservation.starts)
    if status: q = q.where(Reservation.status == status)
    keys = ("id", "name", "phone", "email", "notes", "guests", "starts", "status", "table_id")
    return [{k: getattr(x, k) for k in keys} for x in db.scalars(q)]

def owned(db, model, id, u):
    row = db.get(model, id, with_for_update=True)
    if not row or row.restaurant_id != u.restaurant_id: raise Err(404, "Not found")
    return row

@app.post("/reservations/{id}/approve")
def approve(id: int, d: Approve, u=Depends(current_user), db=Depends(get_db)):
    t = owned(db, Table, d.table_id, u)  # row lock: one approval per table at a time
    x = owned(db, Reservation, id, u)
    if x.status not in ("pending", "waitlisted"): raise Err(409, "Not awaiting approval")
    if x.guests > t.capacity: raise Err(409, "Table too small")
    clash = db.scalar(select(Reservation.id).where(
        Reservation.table_id == t.id, Reservation.status == "approved",
        Reservation.starts < x.ends, Reservation.ends > x.starts).limit(1))
    if clash: raise Err(409, "Table already booked for that time")
    x.status, x.table_id = "approved", t.id
    db.commit()
    channels.notify(db, x)
    return {"status": "approved"}

@app.post("/reservations/{id}/{action}")
def change(id: int, action: str, u=Depends(current_user), db=Depends(get_db)):
    rules = {"waitlist": ({"pending"}, "waitlisted"), "reject": ({"pending", "waitlisted"}, "rejected"),
             "cancel": ({"pending", "waitlisted", "approved"}, "cancelled"),
             "complete": ({"approved"}, "completed"), "no-show": ({"approved"}, "no_show")}
    if action not in rules: raise Err(404, "Unknown action")
    x = owned(db, Reservation, id, u)
    if x.status not in rules[action][0]: raise Err(409, f"Cannot {action} a {x.status} booking")
    x.status = rules[action][1]
    db.commit()
    channels.notify(db, x)
    return {"status": rules[action][1]}

class Settings(BaseModel):
    opens: time
    closes: time
    duration_min: int = Field(ge=15, le=480)
    max_party: int = Field(ge=1, le=100)
    location: str = Field("", max_length=200)
    closed_days: str = Field("", pattern="^[0-6]{0,6}$")

class WalkIn(BaseModel):
    name: str = Field(min_length=2)
    phone: str = Field("", max_length=16)
    guests: int = Field(ge=1)
    starts: datetime
    table_id: int

@app.get("/settings")
def settings(u=Depends(current_user), db=Depends(get_db)):
    r, p = db.get(Restaurant, u.restaurant_id), db.get(Profile, u.restaurant_id)
    keys = ("slug", "opens", "closes", "duration_min", "max_party")
    return {**{k: getattr(r, k) for k in keys}, "location": p.location if p else "", "closed_days": p.closed_days if p else ""}

@app.put("/settings")
def save_settings(d: Settings, u=Depends(current_user), db=Depends(get_db)):
    if u.role == "receptionist": raise Err(403, "Manager or owner only")
    if d.opens >= d.closes: raise Err(422, "Closing time must be after opening time")
    r = db.get(Restaurant, u.restaurant_id)
    p = db.get(Profile, r.id) or Profile(restaurant_id=r.id)
    for k in ("opens", "closes", "duration_min", "max_party"): setattr(r, k, getattr(d, k))
    p.location, p.closed_days = d.location, d.closed_days
    save(db, p)
    return {"ok": True}

@app.post("/walkins", status_code=201)
def walk_in(d: WalkIn, u=Depends(current_user), db=Depends(get_db)):
    r = db.get(Restaurant, u.restaurant_id)
    start = d.starts.replace(tzinfo=None)
    x = Reservation(restaurant_id=r.id, ref=secrets.token_urlsafe(12), name=d.name, phone=d.phone, email="",
                    notes="Added by staff", guests=d.guests, starts=start, ends=start + timedelta(minutes=r.duration_min))
    db.add(x); db.flush()
    try:
        return approve(x.id, Approve(table_id=d.table_id), u, db)
    except Err:
        db.rollback(); raise

def admin(x_admin_key: str = Header("")):
    key = os.getenv("ADMIN_KEY", "")
    if len(key) < 24 or not secrets.compare_digest(x_admin_key.encode(), key.encode()):
        raise Err(403, "Wrong admin key, or ADMIN_KEY (24+ characters) is not set")

class AccountIn(BaseModel):
    paid_until: str = Field("", pattern=r"^(\d{4}-\d\d-\d\d)?$")
    suspended: bool = False

@app.get("/admin/restaurants", dependencies=[Depends(admin)])
def all_restaurants(db=Depends(get_db)):
    def row(r):
        a = db.get(Account, r.id)
        return {"id": r.id, "name": r.name, "paid_until": a.paid_until if a else "", "suspended": bool(a and a.suspended)}
    return [row(r) for r in db.scalars(select(Restaurant).order_by(Restaurant.name))]

@app.post("/admin/restaurants/{id}", dependencies=[Depends(admin)])
def set_account(id: int, d: AccountIn, db=Depends(get_db)):
    if not db.get(Restaurant, id): raise Err(404, "Not found")
    a = db.get(Account, id) or Account(restaurant_id=id)
    a.paid_until, a.suspended = d.paid_until, d.suspended
    save(db, a)
    return {"ok": True}

from . import channels  # noqa: E402  (needs the definitions above)
app.include_router(channels.router)
