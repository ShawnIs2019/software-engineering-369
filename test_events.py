"""Tests for event browsing, search/filter, and organizer CRUD (FR2, FR3)."""
import unittest
from datetime import datetime, timedelta

from cems import create_app, db
from cems.models import EVENT_APPROVED, ORGANIZER, STUDENT, Event, User

PASSWORD = "correct-horse"


def future(days=30):
    return datetime.now() + timedelta(days=days)


def valid_event(**overrides):
    data = {
        "title": "Spring Career Fair",
        "description": "Meet employers on campus.",
        "starts_at": future().strftime("%Y-%m-%dT%H:%M"),
        "location": "Student Center",
        "capacity": "100",
        "category": "Career",
    }
    data.update(overrides)
    return data


class EventsTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        })
        self.client = self.app.test_client()
        with self.app.app_context():
            self.organizer = self._make_user("Olivia Organizer", "olivia@bowie.edu", ORGANIZER)
            self.other_organizer = self._make_user("Omar Organizer", "omar@bowie.edu", ORGANIZER)
            self.student = self._make_user("Sam Student", "sam@bowie.edu", STUDENT)

    def tearDown(self):
        with self.app.app_context():
            db.drop_all()

    def _make_user(self, name, email, role):
        user = User(name=name, email=email, role=role)
        user.set_password(PASSWORD)
        db.session.add(user)
        db.session.commit()
        return user

    def _make_event(self, organizer, **overrides):
        event = Event(
            title="Spring Career Fair",
            description="Meet employers on campus.",
            starts_at=future(),
            location="Student Center",
            capacity=100,
            category="Career",
            organizer_id=organizer.id,
            status=EVENT_APPROVED,
        )
        for key, value in overrides.items():
            setattr(event, key, value)
        db.session.add(event)
        db.session.commit()
        return event

    def login(self, email):
        return self.client.post("/login", data={"email": email, "password": PASSWORD})


class BrowseTests(EventsTestCase):
    def test_browse_lists_approved_events(self):
        self._make_event(self.organizer)
        response = self.client.get("/events")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Spring Career Fair", response.data)

    def test_search_by_keyword(self):
        self._make_event(self.organizer)
        self._make_event(self.organizer, title="Game Night", description="Board games.", category="Social")
        response = self.client.get("/events?q=Career")
        self.assertIn(b"Spring Career Fair", response.data)
        self.assertNotIn(b"Game Night", response.data)

    def test_filter_by_category(self):
        self._make_event(self.organizer)
        self._make_event(self.organizer, title="Game Night", description="Board games.", category="Social")
        response = self.client.get("/events?category=Social")
        self.assertIn(b"Game Night", response.data)
        self.assertNotIn(b"Spring Career Fair", response.data)

    def test_filter_by_date(self):
        day = future(days=30).date().isoformat()
        self._make_event(self.organizer)
        self._make_event(self.organizer, title="Later Event", starts_at=future(days=60))
        response = self.client.get(f"/events?date={day}")
        self.assertIn(b"Spring Career Fair", response.data)
        self.assertNotIn(b"Later Event", response.data)

    def test_event_detail_page(self):
        event = self._make_event(self.organizer)
        response = self.client.get(f"/events/{event.id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Student Center", response.data)


class ManageTests(EventsTestCase):
    def test_organizer_can_create_event(self):
        self.login("olivia@bowie.edu")
        response = self.client.post("/events/new", data=valid_event())
        self.assertEqual(response.status_code, 302)
        self.assertIn("/events/", response.headers["Location"])
        with self.app.app_context():
            event = Event.query.filter_by(title="Spring Career Fair").first()
            self.assertIsNotNone(event)
            self.assertEqual(event.organizer_id, self.organizer.id)

    def test_create_sets_event_to_pending(self):
        self.login("olivia@bowie.edu")
        self.client.post("/events/new", data=valid_event())
        with self.app.app_context():
            event = Event.query.filter_by(title="Spring Career Fair").first()
            self.assertIsNotNone(event)
            self.assertEqual(event.status, "pending")

    def test_student_cannot_create_event(self):
        self.login("sam@bowie.edu")
        response = self.client.post("/events/new", data=valid_event())
        self.assertEqual(response.status_code, 403)

    def test_create_requires_login(self):
        response = self.client.get("/events/new")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_create_rejects_past_date(self):
        self.login("olivia@bowie.edu")
        past = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
        response = self.client.post("/events/new", data=valid_event(starts_at=past))
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"future", response.data)

    def test_create_rejects_bad_capacity(self):
        self.login("olivia@bowie.edu")
        response = self.client.post("/events/new", data=valid_event(capacity="0"))
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Capacity", response.data)

    def test_organizer_can_edit_own_event(self):
        event = self._make_event(self.organizer)
        self.login("olivia@bowie.edu")
        response = self.client.post(
            f"/events/{event.id}/edit", data=valid_event(title="Updated Fair")
        )
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            self.assertEqual(Event.query.get(event.id).title, "Updated Fair")

    def test_other_organizer_cannot_edit(self):
        event = self._make_event(self.organizer)
        self.login("omar@bowie.edu")
        response = self.client.post(
            f"/events/{event.id}/edit", data=valid_event(title="Hijacked")
        )
        self.assertEqual(response.status_code, 403)

    def test_organizer_can_delete_own_event(self):
        event = self._make_event(self.organizer)
        self.login("olivia@bowie.edu")
        response = self.client.post(f"/events/{event.id}/delete")
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            self.assertIsNone(Event.query.get(event.id))


if __name__ == "__main__":
    unittest.main()
