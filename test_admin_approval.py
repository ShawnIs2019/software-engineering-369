"""Tests for admin approval of events (FR7)."""
import unittest
from datetime import datetime, timedelta

from cems import create_app, db
from cems.models import (
    ADMIN,
    EVENT_APPROVED,
    EVENT_PENDING,
    EVENT_REJECTED,
    ORGANIZER,
    STUDENT,
    Event,
    User,
)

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


class ApprovalTestCase(unittest.TestCase):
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
            self.admin = self._make_user("Ada Admin", "ada@bowie.edu", ADMIN)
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

    def _make_event(self, organizer, status=EVENT_APPROVED, **overrides):
        event = Event(
            title="Spring Career Fair",
            description="Meet employers on campus.",
            starts_at=future(),
            location="Student Center",
            capacity=100,
            category="Career",
            organizer_id=organizer.id,
            status=status,
        )
        for key, value in overrides.items():
            setattr(event, key, value)
        db.session.add(event)
        db.session.commit()
        return event

    def login(self, email):
        return self.client.post("/login", data={"email": email, "password": PASSWORD})

    def get_event(self, event_id):
        with self.app.app_context():
            return Event.query.get(event_id)


class NewEventPendingTests(ApprovalTestCase):
    def test_new_event_is_pending_and_hidden(self):
        self.login("olivia@bowie.edu")
        response = self.client.post("/events/new", data=valid_event())
        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            event = Event.query.filter_by(title="Spring Career Fair").first()
            self.assertIsNotNone(event)
            self.assertEqual(event.status, EVENT_PENDING)
        response = self.client.get("/events")
        self.assertNotIn(b"Spring Career Fair", response.data)

    def test_pending_detail_is_404_for_students(self):
        event = self._make_event(self.organizer, status=EVENT_PENDING)
        self.login("sam@bowie.edu")
        response = self.client.get(f"/events/{event.id}")
        self.assertEqual(response.status_code, 404)

    def test_pending_detail_is_404_when_logged_out(self):
        event = self._make_event(self.organizer, status=EVENT_PENDING)
        response = self.client.get(f"/events/{event.id}")
        self.assertEqual(response.status_code, 404)

    def test_organizer_can_view_own_pending_detail(self):
        event = self._make_event(self.organizer, status=EVENT_PENDING)
        self.login("olivia@bowie.edu")
        response = self.client.get(f"/events/{event.id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Spring Career Fair", response.data)

    def test_admin_can_view_pending_detail(self):
        event = self._make_event(self.organizer, status=EVENT_PENDING)
        self.login("ada@bowie.edu")
        response = self.client.get(f"/events/{event.id}")
        self.assertEqual(response.status_code, 200)


class ApprovalQueueTests(ApprovalTestCase):
    def test_admin_approve_lists_event(self):
        event = self._make_event(self.organizer, status=EVENT_PENDING)
        self.login("ada@bowie.edu")
        response = self.client.post(f"/admin/events/{event.id}/approve")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.get_event(event.id).status, EVENT_APPROVED)
        response = self.client.get("/events")
        self.assertIn(b"Spring Career Fair", response.data)

    def test_admin_reject_hides_event(self):
        event = self._make_event(self.organizer, status=EVENT_PENDING)
        self.login("ada@bowie.edu")
        response = self.client.post(f"/admin/events/{event.id}/reject")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.get_event(event.id).status, EVENT_REJECTED)
        response = self.client.get("/events")
        self.assertNotIn(b"Spring Career Fair", response.data)

    def test_admin_queue_lists_pending_events(self):
        self._make_event(self.organizer, status=EVENT_PENDING)
        self.login("ada@bowie.edu")
        response = self.client.get("/admin/events")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Spring Career Fair", response.data)

    def test_student_cannot_access_admin_queue(self):
        self.login("sam@bowie.edu")
        response = self.client.get("/admin/events")
        self.assertEqual(response.status_code, 403)

    def test_organizer_cannot_access_admin_queue(self):
        self.login("olivia@bowie.edu")
        response = self.client.get("/admin/events")
        self.assertEqual(response.status_code, 403)

    def test_student_cannot_approve(self):
        event = self._make_event(self.organizer, status=EVENT_PENDING)
        self.login("sam@bowie.edu")
        response = self.client.post(f"/admin/events/{event.id}/approve")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.get_event(event.id).status, EVENT_PENDING)

    def test_admin_queue_requires_login(self):
        response = self.client.get("/admin/events")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_editing_rejected_event_resubmits_it(self):
        event = self._make_event(self.organizer, status=EVENT_REJECTED)
        self.login("olivia@bowie.edu")
        response = self.client.post(
            f"/events/{event.id}/edit", data=valid_event(title="Updated Fair")
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.get_event(event.id).status, EVENT_PENDING)


if __name__ == "__main__":
    unittest.main()
