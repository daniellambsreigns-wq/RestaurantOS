import os, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
os.environ["DATABASE_URL"] = "sqlite:///" + tempfile.mkdtemp() + "/t.db"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
from fastapi.testclient import TestClient
from app.main import app
c = TestClient(app)

def owner(slug):
    cred = {"email": f"{slug}@x.com", "password": "password123"}
    assert c.post("/auth/register", json={**cred, "restaurant_name": slug, "slug": slug}).status_code == 201
    return {"Authorization": "Bearer " + c.post("/auth/login", json=cred).json()["access_token"]}

def test_isolation_and_double_booking():
    a, b = owner("cafe-a"), owner("cafe-b")
    table = c.post("/tables", json={"name": "T1", "capacity": 4}, headers=a).json()["id"]
    body = {"name": "Test Guest", "phone": "+256700000000", "email": "g@x.com", "guests": 2, "starts": "2099-01-01T12:00:00"}
    for _ in range(2):
        assert c.post("/restaurants/cafe-a/reservations", json=body).json()["status"] == "pending"
    ids = [x["id"] for x in c.get("/reservations", headers=a).json()]
    assert c.get("/reservations", headers=b).json() == []
    assert c.post(f"/reservations/{ids[0]}/approve", json={"table_id": table}, headers=b).status_code == 404
    assert c.post(f"/reservations/{ids[0]}/reject", headers=b).status_code == 404
    with ThreadPoolExecutor(2) as pool:
        codes = pool.map(lambda i: c.post(f"/reservations/{i}/approve", json={"table_id": table}, headers=a).status_code, ids)
    assert sorted(codes) == [200, 409]
    assert c.get("/reservations").status_code in (401, 403)

def test_waitlist_then_approve():
    h = owner("cafe-w")
    t = c.post("/tables", json={"name": "T1", "capacity": 4}, headers=h).json()["id"]
    c.post("/restaurants/cafe-w/reservations", json={"name": "Test Guest", "phone": "+256700000000", "email": "g@x.com", "guests": 2, "starts": "2099-01-01T12:00:00"})
    i = c.get("/reservations", headers=h).json()[0]["id"]
    assert c.post(f"/reservations/{i}/waitlist", headers=h).json()["status"] == "waitlisted"
    assert c.post(f"/reservations/{i}/approve", json={"table_id": t}, headers=h).status_code == 200

def test_chat_books_and_unsigned_webhook_is_refused():
    h = owner("cafe-c")
    say = lambda t: c.post("/chat/test", json={"text": t}, headers=h).json()["reply"]
    assert "name" in say("Table for 4 tomorrow at 7pm")
    assert "YES" in say("Test Guest")
    assert "Request sent" in say("yes")
    x = c.get("/reservations", headers=h).json()[0]
    assert (x["guests"], x["status"], x["starts"][11:16]) == (4, "pending", "19:00")
    assert c.post("/hooks/meta", json={}).status_code == 403

def test_settings_and_walkins():
    h = owner("cafe-s")
    t = c.post("/tables", json={"name": "T1", "capacity": 4}, headers=h).json()["id"]
    walk = {"name": "Walk In", "guests": 2, "starts": "2099-01-01T12:00:00", "table_id": t}
    assert c.post("/walkins", json=walk, headers=h).status_code == 201
    assert c.post("/walkins", json=walk, headers=h).status_code == 409
    assert len(c.get("/reservations", headers=h).json()) == 1
    s = {"opens": "10:00", "closes": "20:00", "duration_min": 60, "max_party": 6, "closed_days": "0123456"[:6]}
    assert c.put("/settings", json=s, headers=h).status_code == 200
    body = {"name": "Test Guest", "phone": "+256700000000", "email": "g@x.com", "guests": 2, "starts": "2099-01-01T12:00:00"}
    r = c.post("/restaurants/cafe-s/reservations", json=body)
    assert r.status_code == 422 and "closed" in r.json()["detail"]

def test_admin_can_suspend():
    h = owner("cafe-z")
    assert c.get("/admin/restaurants").status_code == 403
    os.environ["ADMIN_KEY"] = "k" * 32
    k = {"x-admin-key": "k" * 32}
    i = next(r["id"] for r in c.get("/admin/restaurants", headers=k).json() if r["name"] == "cafe-z")
    assert c.post(f"/admin/restaurants/{i}", json={"suspended": True}, headers=k).status_code == 200
    assert c.get("/tables", headers=h).status_code == 403
    assert "cafe-z" not in [r["slug"] for r in c.get("/restaurants").json()]
