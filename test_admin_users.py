"""Tests for admin user management (FR8)."""
import unittest

from cems import create_app, db
from cems.models import ADMIN, ORGANIZER, STUDENT, Event, User
from datetime import datetime, timedelta

PASSWORD = "correct-horse"


class UsersTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        })
        self.client = self.app.test_client()
        with self.app.app_context():
            self.admin = self._make_user("Ada Admin", "ada@bowie.edu", ADMIN)
            self.admin2 = self._make_user("Alex Admin", "alex@bowie.edu", ADMIN)
            self.organizer = self._make_user(
                "Olivia Organizer", "olivia@bowie.edu", ORGANIZER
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

    def login(self, email):
        return self.client.post("/login", data={"email": email, "password": PASSWORD})

    def get_user(self, user_id):
        with self.app.app_context():
            return User.query.get(user_id)


class ManageUsersTests(UsersTestCase):
    def test_admin_can_view_users(self):
        self.login("ada@bowie.edu")
        response = self.client.get("/admin/users")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Sam Student", response.data)
        self.assertIn(b"sam@bowie.edu", response.data)

    def test_student_cannot_view_users(self):
        self.login("sam@bowie.edu")
        response = self.client.get("/admin/users")
        self.assertEqual(response.status_code, 403)

    def test_admin_can_change_role(self):
        self.login("ada@bowie.edu")
        response = self.client.post(
            f"/admin/users/{self.student.id}/role", data={"role": ORGANIZER}
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.get_user(self.student.id).role, ORGANIZER)

    def test_change_role_rejects_invalid_role(self):
        self.login("ada@bowie.edu")
        response = self.client.post(
            f"/admin/users/{self.student.id}/role", data={"role": "superuser"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.get_user(self.student.id).role, STUDENT)

    def test_admin_cannot_change_own_role(self):
        self.login("ada@bowie.edu")
        response = self.client.post(
            f"/admin/users/{self.admin.id}/role", data={"role": STUDENT}
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.get_user(self.admin.id).role, ADMIN)

    def test_cannot_demote_self_when_last_admin(self):
        # Remove the second admin first, so Ada is the last admin left.
        self.login("ada@bowie.edu")
        self.client.post(f"/admin/users/{self.admin2.id}/delete")
        self.client.post(
            f"/admin/users/{self.admin.id}/role", data={"role": STUDENT}
        )
        # Self-change is blocked, so the last admin cannot be demoted.
        self.assertEqual(self.get_user(self.admin.id).role, ADMIN)

    def test_disabled_user_cannot_log_in(self):
        self.login("ada@bowie.edu")
        self.client.post(f"/admin/users/{self.student.id}/disable")
        self.assertFalse(self.get_user(self.student.id).is_active)
        response = self.login("sam@bowie.edu")
        self.assertEqual(response.status_code, 403)
        self.assertIn(b"disabled", response.data)

    def test_disable_then_enable(self):
        self.login("ada@bowie.edu")
        self.client.post(f"/admin/users/{self.student.id}/disable")
        response = self.client.post(f"/admin/users/{self.student.id}/enable")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(self.get_user(self.student.id).is_active)
        response = self.login("sam@bowie.edu")
        self.assertEqual(response.status_code, 302)

    def test_admin_cannot_disable_self(self):
        self.login("ada@bowie.edu")
        self.client.post(f"/admin/users/{self.admin.id}/disable")
        self.assertTrue(self.get_user(self.admin.id).is_active)

    def test_delete_student_with_no_events(self):
        self.login("ada@bowie.edu")
        response = self.client.post(f"/admin/users/{self.student.id}/delete")
        self.assertEqual(response.status_code, 302)
        self.assertIsNone(self.get_user(self.student.id))

    def test_admin_cannot_delete_self(self):
        self.login("ada@bowie.edu")
        self.client.post(f"/admin/users/{self.admin.id}/delete")
        self.assertIsNotNone(self.get_user(self.admin.id))

    def test_delete_refused_when_user_has_events(self):
        with self.app.app_context():
            event = Event(
                title="Spring Career Fair",
                description="Meet employers.",
                starts_at=datetime.now() + timedelta(days=30),
                location="Student Center",
                capacity=100,
                category="Career",
                organizer_id=self.organizer.id,
            )
            db.session.add(event)
            db.session.commit()
        self.login("ada@bowie.edu")
        response = self.client.post(f"/admin/users/{self.organizer.id}/delete")
        self.assertEqual(response.status_code, 302)
        self.assertIsNotNone(self.get_user(self.organizer.id))


if __name__ == "__main__":
    unittest.main()
