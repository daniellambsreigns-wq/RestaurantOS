"""Booking assistant shared by WhatsApp, SMS, Messenger, Instagram, voice and the test chat."""
import os, re, hmac, hashlib, logging
from datetime import datetime, timedelta
from xml.sax.saxutils import escape
import httpx
from fastapi import APIRouter, Request, Depends, HTTPException as Err, Response
from pydantic import BaseModel
from sqlalchemy import JSON, select
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base, engine, Restaurant, Reservation
from .main import book, Booking, get_db, current_user, EAT

env = os.getenv
router = APIRouter()

class Chat(Base):
    __tablename__ = "chats"
    key: Mapped[str] = mapped_column(primary_key=True)
    data: Mapped[dict] = mapped_column(JSON, default=dict)

class Contact(Base):
    __tablename__ = "reservation_contacts"
    reservation_id: Mapped[int] = mapped_column(primary_key=True)
    channel: Mapped[str]
    address: Mapped[str]
    delivery: Mapped[str] = mapped_column(default="none")  # sent | failed | not_configured

Base.metadata.create_all(engine)

def parse(text, d):
    t, now = text.lower(), datetime.now(EAT)
    if "tomorrow" in t: d["date"] = (now + timedelta(1)).date().isoformat()
    elif "today" in t or "tonight" in t: d["date"] = now.date().isoformat()
    elif m := re.search(r"\b(\d{1,2})/(\d{1,2})\b", t):
        try:
            day = now.date().replace(month=int(m[2]), day=int(m[1]))
            d["date"] = (day if day >= now.date() else day.replace(year=day.year + 1)).isoformat()
        except ValueError: pass
    if m := re.search(r"\b(\d{1,2}):(\d{2})\s*(am|pm)?|\b(\d{1,2})\s*(am|pm)\b", t):
        h, mins, half = int(m[1] or m[4]), int(m[2] or 0), m[3] or m[5]
        if half: h = h % 12 + (12 if half == "pm" else 0)
        if h < 24 and mins < 60: d["time"] = f"{h:02}:{mins:02}"
    if m := re.search(r"(?:for|table of)\s+(\d{1,2})\b(?!\s*[:/ap])|\b(\d{1,2})\s*(?:people|guests|pax)", t):
        d["guests"] = int(m[1] or m[2])

def finish(db, slug, channel, address, d):
    x = Booking.model_construct(name=d["name"], phone=d["phone"], email="", notes=f"Booked by {channel}",
        guests=d["guests"], starts=datetime.fromisoformat(f"{d['date']}T{d['time']}"))
    ref = book(slug, x, db)["ref"]
    rid = db.scalar(select(Reservation.id).where(Reservation.ref == ref))
    db.add(Contact(reservation_id=rid, channel=channel, address=address)); db.commit()

def reply(db, slug, channel, address, text, msg_id=None):
    key = f"{slug}:{channel}:{address}"
    chat = db.get(Chat, key) or Chat(key=key, data={})
    d, text = dict(chat.data), text.strip()[:200]
    if msg_id and d.get("last") == msg_id: return None  # provider retry
    asked = d.get("asked")
    def save(answer, data):
        chat.data = {**data, "last": msg_id}; db.add(chat); db.commit(); return answer
    if text.lower() in ("cancel", "restart"): return save("Cleared. Send a new request any time.", {})
    if asked == "confirm" and text.lower() in ("yes", "y"):
        try: finish(db, slug, channel, address, d)
        except Err as e: return save(f"{e.detail}. Please send another date and time.", {k: d[k] for k in ("guests", "name", "phone") if k in d} | {"asked": "date"})
        return save("Request sent. It is not confirmed until the restaurant approves it.", {})
    if asked == "name" and len(text) >= 2: d["name"] = text
    elif asked == "phone" and re.fullmatch(r"\+?[0-9 ]{9,16}", text): d["phone"] = text
    elif asked == "guests" and text.isdigit(): d["guests"] = int(text)
    else: parse(text, d)
    if channel in ("whatsapp", "sms", "test"): d["phone"] = "+" + address.lstrip("+")
    for field, question in (("date", "Which date? Say today, tomorrow or DD/MM."), ("time", "What time? For example 7pm."),
                            ("guests", "How many guests?"), ("name", "What name is the booking under?"), ("phone", "What phone number can we reach you on?")):
        if not d.get(field): return save(question, {**d, "asked": field})
    return save(f"{d['guests']} guests on {d['date']} at {d['time']} for {d['name']}. Reply YES to send, or CANCEL.", {**d, "asked": "confirm"})

def send(channel, to, text):
    """Returns sent | failed | not_configured. Never reports success without the provider's."""
    graph = f"https://graph.facebook.com/{env('META_API_VERSION', 'v23.0')}"
    try:
        if channel == "whatsapp" and env("WHATSAPP_TOKEN"):
            r = httpx.post(f"{graph}/{env('WHATSAPP_PHONE_ID')}/messages", headers={"Authorization": f"Bearer {env('WHATSAPP_TOKEN')}"},
                json={"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": text}}, timeout=10)
        elif channel in ("messenger", "instagram") and env("META_PAGE_TOKEN"):
            r = httpx.post(f"{graph}/me/messages", params={"access_token": env("META_PAGE_TOKEN")},
                json={"recipient": {"id": to}, "messaging_type": "RESPONSE", "message": {"text": text}}, timeout=10)
        elif channel in ("sms", "voice") and env("AT_API_KEY"):
            host = "api.sandbox.africastalking.com" if env("AT_USERNAME") == "sandbox" else "api.africastalking.com"
            r = httpx.post(f"https://{host}/version1/messaging", headers={"apiKey": env("AT_API_KEY"), "Accept": "application/json"},
                data={"username": env("AT_USERNAME"), "to": to, "message": text}, timeout=10)
            if r.is_success and not any(x.get("status") == "Success" for x in r.json().get("SMSMessageData", {}).get("Recipients", [])):
                return "failed"
        else: return "not_configured"
        return "sent" if r.is_success else "failed"
    except (httpx.HTTPError, ValueError):
        logging.warning("Could not send %s message", channel)
        return "failed"

def notify(db, x):
    c = db.get(Contact, x.id)
    if not c: return
    text = f"Your booking for {x.starts:%d/%m at %H:%M} is now {x.status}."
    c.delivery = send(c.channel, c.address, text); db.commit()

def slug():
    if not env("CHANNEL_RESTAURANT"): raise Err(503, "CHANNEL_RESTAURANT is not set")
    return env("CHANNEL_RESTAURANT")

def check(secret):
    if not env("WEBHOOK_SECRET") or not hmac.compare_digest(secret, env("WEBHOOK_SECRET")): raise Err(404, "Not found")

@router.get("/hooks/meta")
def verify(request: Request):
    q = request.query_params
    if not env("META_VERIFY_TOKEN") or q.get("hub.verify_token") != env("META_VERIFY_TOKEN"): raise Err(403, "Bad token")
    return Response(q.get("hub.challenge", ""))

@router.post("/hooks/meta")
async def meta(request: Request, db=Depends(get_db)):
    raw, key = await request.body(), env("META_APP_SECRET")
    good = key and "sha256=" + hmac.new(key.encode(), raw, hashlib.sha256).hexdigest()
    if not good or not hmac.compare_digest(good.encode(), request.headers.get("x-hub-signature-256", "").encode()):
        raise Err(403, "Bad signature")
    body = await request.json()
    kind = {"instagram": "instagram", "page": "messenger"}.get(body.get("object"), "whatsapp")
    for entry in body.get("entry", []):
        found = [(m["from"], m["text"]["body"], m["id"]) for c in entry.get("changes", [])
                 for m in c.get("value", {}).get("messages", []) if m.get("type") == "text"]
        found += [(m["sender"]["id"], m["message"]["text"], m["message"]["mid"]) for m in entry.get("messaging", [])
                  if m.get("message", {}).get("text") and not m["message"].get("is_echo")]
        for sender, text, mid in found:
            if answer := reply(db, slug(), kind, sender, text, mid): send(kind, sender, answer)
    return {"ok": True}

@router.post("/hooks/sms/{secret}")
async def sms(secret: str, request: Request, db=Depends(get_db)):
    check(secret); f = await request.form()
    if answer := reply(db, slug(), "sms", f["from"], f["text"], f.get("id")): send("sms", f["from"], answer)
    return {"ok": True}

@router.post("/hooks/voice/{secret}")
async def voice(secret: str, request: Request, db=Depends(get_db)):
    """Keypad booking. The caller enters DDMM, HHMM and guests."""
    check(secret); f = await request.form()
    if f.get("isActive") == "0": return Response("")
    digits, say = f.get("dtmfDigits", ""), "To book, enter day and month as four digits, then time as four digits, then number of guests, then hash."
    def xml(body): return Response(f"<?xml version='1.0' encoding='UTF-8'?><Response>{body}</Response>", media_type="application/xml")
    if m := re.fullmatch(r"(\d\d)(\d\d)(\d\d)(\d\d)(\d{1,2})", digits):
        d = {"name": "Phone caller", "phone": f["callerNumber"], "guests": int(m[5])}
        parse(f"{m[1]}/{m[2]} {m[3]}:{m[4]}", d)
        try:
            if "date" not in d or "time" not in d or not d["guests"]: raise Err(422, "Invalid date or time")
            finish(db, slug(), "voice", f["callerNumber"], d)
            return xml("<Say>Your request was sent. The restaurant still needs to approve it. Goodbye.</Say>")
        except Err as e:
            say = f"{e.detail}. {say}"
    url = f"{env('PUBLIC_URL', '')}/api/hooks/voice/{secret}"
    return xml(f'<GetDigits timeout="30" finishOnKey="#" callbackUrl="{escape(url)}"><Say>{escape(say)}</Say></GetDigits>')

class Message(BaseModel):
    text: str

@router.post("/chat/test")
def test_chat(m: Message, u=Depends(current_user), db=Depends(get_db)):
    r = db.get(Restaurant, u.restaurant_id)
    return {"reply": reply(db, r.slug, "test", f"+25670000{u.id:04}", m.text)}
