"""A customer who wants to list a business can become a business owner (UC-10)."""
from app.core.security import hash_password
from app.models.user import User, UserRole
from tests.conftest import TestingSessionLocal, auth, login, register

PREFIX = "/api/v1"

BUSINESS = {
    "name": "Brew & Bloom",
    "tagline": "Specialty coffee",
    "tone": "emerald",
    "latitude": 33.68,
    "longitude": 73.04,
    "services": [{"name": "Pour over", "price": "$$"}],
    "hours": [{"day_of_week": 0, "opens": "08:00", "closes": "20:00"}],
}


def test_a_customer_becomes_an_owner_and_can_then_list_a_business(client):
    register(client, "c@khojlo.app", role="customer")
    token = login(client, "c@khojlo.app")
    assert client.post(f"{PREFIX}/businesses", headers=auth(token), json=BUSINESS).status_code == 403

    r = client.post(f"{PREFIX}/users/me/become-owner", headers=auth(token))
    assert r.status_code == 200, r.text
    assert r.json()["role"] == "business_owner"
    assert client.get(f"{PREFIX}/users/me", headers=auth(token)).json()["role"] == "business_owner"

    # The same token works: the role is read from the database on every request.
    assert client.get(f"{PREFIX}/businesses/mine", headers=auth(token)).json() == []
    created = client.post(f"{PREFIX}/businesses", headers=auth(token), json=BUSINESS)
    assert created.status_code == 201, created.text


def test_becoming_an_owner_twice_changes_nothing(client):
    register(client, "o@khojlo.app", role="business_owner")
    token = login(client, "o@khojlo.app")
    for _ in range(2):
        r = client.post(f"{PREFIX}/users/me/become-owner", headers=auth(token))
        assert r.status_code == 200
        assert r.json()["role"] == "business_owner"


def test_my_businesses_stay_in_order_after_an_edit(client):
    """The app opens on the first one. PostgreSQL moves edited rows; SQLite doesn't."""
    register(client, "o@khojlo.app", role="business_owner")
    owner = auth(login(client, "o@khojlo.app"))
    ids = [client.post(f"{PREFIX}/businesses", headers=owner,
                       json=BUSINESS | {"name": name}).json()["id"]
           for name in ("Kitab Ghar", "Chai Adda", "Naya Dhaba")]
    client.patch(f"{PREFIX}/businesses/{ids[0]}", headers=owner, json={"tagline": "New"})
    mine = client.get(f"{PREFIX}/businesses/mine", headers=owner).json()
    assert [b["id"] for b in mine] == ids


def test_an_admin_stays_an_admin(client):
    db = TestingSessionLocal()
    db.add(
        User(
            email="boss@khojlo.app",
            full_name="Boss",
            hashed_password=hash_password("password123"),
            role=UserRole.admin,
        )
    )
    db.commit()
    db.close()
    token = login(client, "boss@khojlo.app")
    r = client.post(f"{PREFIX}/users/me/become-owner", headers=auth(token))
    assert r.status_code == 200
    assert r.json()["role"] == "admin"


def test_it_needs_a_signed_in_user(client):
    assert client.post(f"{PREFIX}/users/me/become-owner").status_code == 401
