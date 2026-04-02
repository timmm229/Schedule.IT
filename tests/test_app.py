"""Tests for Schedule.IT web app."""
import json
import pytest
from datetime import datetime, timedelta, timezone
from app import create_app, db
from app.models import ScheduleLink, Availability, Booking


class TestConfig:
    SECRET_KEY = "test-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    TESTING = True
    OWNER_NAME = "TestOwner"
    OWNER_EMAIL = "test@example.com"
    MAIL_SERVER = ""
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USERNAME = ""
    MAIL_PASSWORD = ""
    MAIL_DEFAULT_SENDER = ""
    APP_URL = "http://localhost:5000"


@pytest.fixture
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def seed_availability(app):
    """Seed Mon-Fri 9am-5pm availability."""
    with app.app_context():
        for day in range(5):  # Mon-Fri
            a = Availability(day_of_week=day, start_time="09:00", end_time="17:00")
            db.session.add(a)
        db.session.commit()


@pytest.fixture
def seed_link(app):
    """Create a 30-min scheduling link."""
    with app.app_context():
        link = ScheduleLink(token="test1234", title="Quick Chat", duration_minutes=30)
        db.session.add(link)
        db.session.commit()
        return "test1234"


# ─── Landing & Dashboard ──────────────────────────────────────────────

class TestPages:
    def test_landing_page(self, client):
        res = client.get("/")
        assert res.status_code == 200
        assert b"Schedule" in res.data

    def test_dashboard_page(self, client):
        res = client.get("/dashboard")
        assert res.status_code == 200
        assert b"Bookings" in res.data


# ─── Availability API ─────────────────────────────────────────────────

class TestAvailability:
    def test_get_empty_availability(self, client):
        res = client.get("/api/availability")
        assert res.status_code == 200
        assert res.json == []

    def test_set_and_get_availability(self, client):
        data = {"slots": [
            {"day_of_week": 0, "start_time": "09:00", "end_time": "17:00"},
            {"day_of_week": 2, "start_time": "10:00", "end_time": "15:00"},
        ]}
        res = client.post("/api/availability", json=data)
        assert res.status_code == 200

        res = client.get("/api/availability")
        assert len(res.json) == 2
        assert res.json[0]["day_of_week"] == 0
        assert res.json[1]["start_time"] == "10:00"

    def test_replace_availability(self, client, seed_availability):
        # Should replace all 5 days with just 1
        data = {"slots": [
            {"day_of_week": 1, "start_time": "08:00", "end_time": "12:00"},
        ]}
        res = client.post("/api/availability", json=data)
        assert res.status_code == 200

        res = client.get("/api/availability")
        assert len(res.json) == 1


# ─── Links API ─────────────────────────────────────────────────────────

class TestLinks:
    def test_create_link(self, client):
        res = client.post("/api/links", json={
            "title": "Interview",
            "description": "30min chat",
            "duration_minutes": 30,
        })
        assert res.status_code == 200
        data = res.json
        assert "token" in data
        assert "url" in data
        assert "Interview" not in data["token"]  # token is a UUID fragment

    def test_create_60min_link(self, client):
        res = client.post("/api/links", json={
            "title": "Deep Dive",
            "duration_minutes": 60,
        })
        assert res.status_code == 200

    def test_deactivate_link(self, client, app, seed_link):
        with app.app_context():
            link = ScheduleLink.query.filter_by(token=seed_link).first()
            res = client.delete(f"/api/links/{link.id}")
            assert res.status_code == 200

            # Should 404 on booking page
            res = client.get(f"/book/{seed_link}")
            assert res.status_code == 404


# ─── Booking Flow ──────────────────────────────────────────────────────

class TestBooking:
    def test_booking_page_renders(self, client, seed_link):
        res = client.get(f"/book/{seed_link}")
        assert res.status_code == 200
        assert b"Quick Chat" in res.data

    def test_booking_page_404_for_invalid_token(self, client):
        res = client.get("/book/nonexistent")
        assert res.status_code == 404

    def test_get_slots_requires_date(self, client, seed_link):
        res = client.get(f"/api/book/{seed_link}/slots")
        assert res.status_code == 400

    def test_get_slots_empty_without_availability(self, client, seed_link):
        # Find next Monday
        today = datetime.now(timezone.utc).date()
        days_until_mon = (7 - today.weekday()) % 7 or 7
        next_mon = today + timedelta(days=days_until_mon)
        res = client.get(f"/api/book/{seed_link}/slots?date={next_mon.isoformat()}")
        assert res.status_code == 200
        assert res.json["slots"] == []

    def test_get_slots_with_availability(self, client, seed_link, seed_availability):
        # Find next Monday (a weekday with availability)
        today = datetime.now(timezone.utc).date()
        days_until_mon = (7 - today.weekday()) % 7 or 7
        next_mon = today + timedelta(days=days_until_mon)
        res = client.get(f"/api/book/{seed_link}/slots?date={next_mon.isoformat()}")
        assert res.status_code == 200
        slots = res.json["slots"]
        assert len(slots) > 0  # Should have slots for 9am-5pm

    def test_create_booking(self, client, app, seed_link, seed_availability):
        # Find next Monday
        today = datetime.now(timezone.utc).date()
        days_until_mon = (7 - today.weekday()) % 7 or 7
        next_mon = today + timedelta(days=days_until_mon)

        # Get a slot
        res = client.get(f"/api/book/{seed_link}/slots?date={next_mon.isoformat()}")
        slots = res.json["slots"]
        assert len(slots) > 0

        # Book the first slot
        slot = slots[0]
        res = client.post(f"/api/book/{seed_link}", json={
            "start_time": slot["start"],
            "guest_name": "Jane Doe",
            "guest_email": "jane@example.com",
            "guest_note": "Looking forward to it!",
        })
        assert res.status_code == 200
        data = res.json
        assert data["status"] == "booked"
        assert "booking_id" in data

        # Verify booking exists
        with app.app_context():
            booking = Booking.query.get(data["booking_id"])
            assert booking is not None
            assert booking.guest_name == "Jane Doe"
            assert booking.guest_email == "jane@example.com"
            assert booking.duration_minutes == 30

    def test_double_booking_conflict(self, client, seed_link, seed_availability):
        today = datetime.now(timezone.utc).date()
        days_until_mon = (7 - today.weekday()) % 7 or 7
        next_mon = today + timedelta(days=days_until_mon)

        res = client.get(f"/api/book/{seed_link}/slots?date={next_mon.isoformat()}")
        slot = res.json["slots"][0]

        # Book once
        client.post(f"/api/book/{seed_link}", json={
            "start_time": slot["start"],
            "guest_name": "Jane",
            "guest_email": "jane@example.com",
        })

        # Try booking same slot again
        res = client.post(f"/api/book/{seed_link}", json={
            "start_time": slot["start"],
            "guest_name": "John",
            "guest_email": "john@example.com",
        })
        assert res.status_code == 409

    def test_booked_slot_not_shown(self, client, seed_link, seed_availability):
        today = datetime.now(timezone.utc).date()
        days_until_mon = (7 - today.weekday()) % 7 or 7
        next_mon = today + timedelta(days=days_until_mon)

        # Get initial slot count
        res = client.get(f"/api/book/{seed_link}/slots?date={next_mon.isoformat()}")
        initial_count = len(res.json["slots"])
        slot = res.json["slots"][0]

        # Book it
        client.post(f"/api/book/{seed_link}", json={
            "start_time": slot["start"],
            "guest_name": "Jane",
            "guest_email": "jane@example.com",
        })

        # Recheck — should have fewer slots
        res = client.get(f"/api/book/{seed_link}/slots?date={next_mon.isoformat()}")
        new_count = len(res.json["slots"])
        assert new_count < initial_count

    def test_confirmation_page(self, client, app, seed_link, seed_availability):
        today = datetime.now(timezone.utc).date()
        days_until_mon = (7 - today.weekday()) % 7 or 7
        next_mon = today + timedelta(days=days_until_mon)

        res = client.get(f"/api/book/{seed_link}/slots?date={next_mon.isoformat()}")
        slot = res.json["slots"][0]

        res = client.post(f"/api/book/{seed_link}", json={
            "start_time": slot["start"],
            "guest_name": "Jane",
            "guest_email": "jane@example.com",
        })
        booking_id = res.json["booking_id"]

        res = client.get(f"/booked/{booking_id}")
        assert res.status_code == 200
        assert b"all set" in res.data


# ─── Bookings Management API ──────────────────────────────────────────

class TestBookingsAPI:
    def test_get_bookings_empty(self, client):
        res = client.get("/api/bookings")
        assert res.status_code == 200
        assert res.json == []

    def test_cancel_booking(self, client, app, seed_link, seed_availability):
        today = datetime.now(timezone.utc).date()
        days_until_mon = (7 - today.weekday()) % 7 or 7
        next_mon = today + timedelta(days=days_until_mon)

        res = client.get(f"/api/book/{seed_link}/slots?date={next_mon.isoformat()}")
        slot = res.json["slots"][0]

        res = client.post(f"/api/book/{seed_link}", json={
            "start_time": slot["start"],
            "guest_name": "Jane",
            "guest_email": "jane@example.com",
        })
        booking_id = res.json["booking_id"]

        # Cancel
        res = client.post(f"/api/bookings/{booking_id}/cancel")
        assert res.status_code == 200

        # Should not appear in bookings list
        res = client.get("/api/bookings")
        assert len(res.json) == 0


# ─── Model Tests ───────────────────────────────────────────────────────

class TestModels:
    def test_schedule_link_repr(self, app):
        with app.app_context():
            link = ScheduleLink(token="abc123", title="Test")
            assert "abc123" in repr(link)

    def test_availability_repr(self, app):
        with app.app_context():
            a = Availability(day_of_week=0, start_time="09:00", end_time="17:00")
            assert "Mon" in repr(a)

    def test_booking_repr(self, app):
        with app.app_context():
            b = Booking(guest_name="Jane", start_time=datetime.now(timezone.utc),
                        end_time=datetime.now(timezone.utc), duration_minutes=30,
                        guest_email="j@e.com", schedule_link_id=1)
            assert "Jane" in repr(b)


# ─── 6-Month Window Test ──────────────────────────────────────────────

class TestSixMonthWindow:
    def test_slots_available_six_months_out(self, client, seed_link, seed_availability):
        """Verify we can get slots up to ~6 months in the future."""
        today = datetime.now(timezone.utc).date()
        # Go 5 months out and find a weekday
        future = today + timedelta(days=150)
        while future.weekday() >= 5:  # Skip weekends
            future += timedelta(days=1)

        res = client.get(f"/api/book/{seed_link}/slots?date={future.isoformat()}")
        assert res.status_code == 200
        assert len(res.json["slots"]) > 0
