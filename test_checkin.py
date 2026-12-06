"""Tests for attendance check-in (FR10) and the confirmation helper (FR9)."""
import unittest
from datetime import datetime, timedelta

from cems import create_app, db
from cems.models import (
    EVENT_APPROVED,
    ORGANIZER,
    STUDENT,
    Event,
    Registration,
    User,
)
from cems.notifications import build_registration_confirmation

PASSWORD = "correct-horse"


def future(days=30):
    return datetime.now() + timedelta(days=days)


class CheckinTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        })
        self.client = self.app.test_client()
        with self.app.app_context():
            self.organizer = self._make_user(
                "Olivia Organizer", "olivia@bowie.edu", ORGANIZER
            )
            self.other_organizer = self._make_user(
                "Omar Organizer", "omar@bowie.edu", ORGANIZER
            )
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

    def _make_event(self, capacity=10):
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
        db.session.add(event)
        db.session.commit()
        return event

    def _register(self, user_id, event_id):
        registration = Registration(user_id=user_id, event_id=event_id)
        db.session.add(registration)
        db.session.commit()
        return registration

    def login(self, email):
        return self.client.post("/login", data={"email": email, "password": PASSWORD})

    def get_registration(self, registration_id):
        with self.app.app_context():
            return Registration.query.get(registration_id)


class CheckinTests(CheckinTestCase):
    def test_organizer_can_check_in(self):
        event = self._make_event()
        registration = self._register(self.student.id, event.id)
        self.login("olivia@bowie.edu")
        response = self.client.post(
            f"/events/{event.id}/check-in/{registration.id}"
        )
        self.assertEqual(response.status_code, 302)
        checked = self.get_registration(registration.id)
        self.assertTrue(checked.checked_in)
        self.assertIsNotNone(checked.checked_in_at)

    def test_check_in_page_shows_counts(self):
        event = self._make_event()
        self._register(self.student.id, event.id)
        self.login("olivia@bowie.edu")
        response = self.client.get(f"/events/{event.id}/check-in")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"0 checked in of 1 registered", response.data)
        self.assertIn(b"Sam Student", response.data)

    def test_counts_update_after_check_in(self):
        event = self._make_event()
        registration = self._register(self.student.id, event.id)
        self.login("olivia@bowie.edu")
        self.client.post(f"/events/{event.id}/check-in/{registration.id}")
        response = self.client.get(f"/events/{event.id}/check-in")
        self.assertIn(b"1 checked in of 1 registered", response.data)

    def test_double_check_in_is_idempotent(self):
        event = self._make_event()
        registration = self._register(self.student.id, event.id)
        self.login("olivia@bowie.edu")
        self.client.post(f"/events/{event.id}/check-in/{registration.id}")
        first_time = self.get_registration(registration.id).checked_in_at
        self.client.post(f"/events/{event.id}/check-in/{registration.id}")
        checked = self.get_registration(registration.id)
        self.assertTrue(checked.checked_in)
        self.assertEqual(checked.checked_in_at, first_time)

    def test_undo_check_in(self):
        event = self._make_event()
        registration = self._register(self.student.id, event.id)
        self.login("olivia@bowie.edu")
        self.client.post(f"/events/{event.id}/check-in/{registration.id}")
        response = self.client.post(
            f"/events/{event.id}/check-in/{registration.id}/undo"
        )
        self.assertEqual(response.status_code, 302)
        checked = self.get_registration(registration.id)
        self.assertFalse(checked.checked_in)
        self.assertIsNone(checked.checked_in_at)

    def test_student_cannot_check_in(self):
        event = self._make_event()
        registration = self._register(self.student.id, event.id)
        self.login("sam@bowie.edu")
        response = self.client.post(
            f"/events/{event.id}/check-in/{registration.id}"
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(self.get_registration(registration.id).checked_in)

    def test_other_organizer_cannot_check_in(self):
        event = self._make_event()
        registration = self._register(self.student.id, event.id)
        self.login("omar@bowie.edu")
        response = self.client.post(
            f"/events/{event.id}/check-in/{registration.id}"
        )
        self.assertEqual(response.status_code, 403)

    def test_check_in_requires_login(self):
        event = self._make_event()
        registration = self._register(self.student.id, event.id)
        response = self.client.get(f"/events/{event.id}/check-in")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])
        response = self.client.post(
            f"/events/{event.id}/check-in/{registration.id}"
        )
        self.assertEqual(response.status_code, 302)


class ConfirmationTests(CheckinTestCase):
    def test_build_registration_confirmation(self):
        event = self._make_event()
        confirmation = build_registration_confirmation(self.student, event)
        self.assertIn("Spring Career Fair", confirmation["subject"])
        self.assertIn("Sam Student", confirmation["body"])
        self.assertIn("Student Center", confirmation["body"])


if __name__ == "__main__":
    unittest.main()
