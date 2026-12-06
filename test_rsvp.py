"""Tests for RSVP, capacity limits, my-events, and attendees (FR4-FR6, FR9)."""
import unittest
from datetime import datetime, timedelta

from cems import create_app, db
from cems.models import EVENT_APPROVED, ORGANIZER, STUDENT, Event, Registration, User

PASSWORD = "correct-horse"


def future(days=30):
    return datetime.now() + timedelta(days=days)


class RsvpTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        })
        self.client = self.app.test_client()
        with self.app.app_context():
            self.organizer = self._make_user("Olivia Organizer", "olivia@bowie.edu", ORGANIZER)
            self.student = self._make_user("Sam Student", "sam@bowie.edu", STUDENT)
            self.student2 = self._make_user("Tina Student", "tina@bowie.edu", STUDENT)

    def tearDown(self):
        with self.app.app_context():
            db.drop_all()

    def _make_user(self, name, email, role):
        user = User(name=name, email=email, role=role)
        user.set_password(PASSWORD)
        db.session.add(user)
        db.session.commit()
        return user

    def _make_event(self, capacity=2, **overrides):
        event = Event(
            title="Spring Career Fair",
            description="Meet employers on campus.",
            starts_at=future(),
            location="Student Center",
            capacity=capacity,
            category="Career",
            organizer_id=self.organizer.id,
            status=EVENT_APPROVED,
        )
        for key, value in overrides.items():
            setattr(event, key, value)
        db.session.add(event)
        db.session.commit()
        return event

    def login(self, email):
        return self.client.post("/login", data={"email": email, "password": PASSWORD})

    def register(self, event_id):
        return self.client.post(f"/events/{event_id}/register")


class RegisterTests(RsvpTestCase):
    def test_student_can_register(self):
        event = self._make_event()
        self.login("sam@bowie.edu")
        response = self.register(event.id)
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            self.assertEqual(Registration.query.count(), 1)
        detail = self.client.get(f"/events/{event.id}")
        self.assertIn(b"You&#39;re registered", detail.data)

    def test_register_shows_confirmation_message(self):
        event = self._make_event()
        self.login("sam@bowie.edu")
        response = self.register(event.id)
        self.assertEqual(response.status_code, 302)
        response = self.client.get(f"/events/{event.id}")
        self.assertIn(b"You&#39;re registered", response.data)

    def test_duplicate_registration_is_rejected(self):
        event = self._make_event()
        self.login("sam@bowie.edu")
        self.register(event.id)
        response = self.register(event.id)
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            self.assertEqual(Registration.query.count(), 1)

    def test_capacity_is_enforced_no_overbooking(self):
        event = self._make_event(capacity=1)
        self.login("sam@bowie.edu")
        self.register(event.id)
        self.login("tina@bowie.edu")
        response = self.register(event.id)
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            self.assertEqual(Registration.query.count(), 1)
        detail = self.client.get(f"/events/{event.id}")
        self.assertIn(b"This event is full", detail.data)

    def test_cancel_frees_a_spot(self):
        event = self._make_event(capacity=1)
        self.login("sam@bowie.edu")
        self.register(event.id)
        response = self.client.post(f"/events/{event.id}/cancel")
        self.assertEqual(response.status_code, 302)
        self.login("tina@bowie.edu")
        response = self.register(event.id)
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            self.assertEqual(Registration.query.count(), 1)
            self.assertEqual(
                Registration.query.first().user_id, self.student2.id
            )

    def test_register_requires_login(self):
        event = self._make_event()
        response = self.register(event.id)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])


class MyEventsTests(RsvpTestCase):
    def test_my_events_lists_my_registrations(self):
        event = self._make_event()
        self.login("sam@bowie.edu")
        self.register(event.id)
        response = self.client.get("/my-events")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Spring Career Fair", response.data)

    def test_my_events_requires_login(self):
        response = self.client.get("/my-events")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])


class AttendeesTests(RsvpTestCase):
    def test_organizer_can_view_attendees(self):
        event = self._make_event()
        self.login("sam@bowie.edu")
        self.register(event.id)
        self.login("olivia@bowie.edu")
        response = self.client.get(f"/events/{event.id}/attendees")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Sam Student", response.data)
        self.assertIn(b"sam@bowie.edu", response.data)

    def test_student_cannot_view_attendees(self):
        event = self._make_event()
        self.login("sam@bowie.edu")
        response = self.client.get(f"/events/{event.id}/attendees")
        self.assertEqual(response.status_code, 403)


if __name__ == "__main__":
    unittest.main()
