import unittest
from cems import create_app, db

class PracticeTestCase(unittest.TestCase):
    def setUp(self):
        # Arrange: fresh app + fresh test database
        self.app = create_app({"TESTING": True})
        self.client = self.app.test_client()
        with self.app.app_context():
            db.create_all()

    def tearDown(self):
        # Clean up: drop the test database
        with self.app.app_context():
            db.drop_all()

    def test_student_cannot_create_event(self):
        # Arrange: register as a student
        self.client.post("/register", data={
            "name": "Test Student", "email": "test@bowiestate.edu",
            "password": "password123", "confirm_password": "password123"})
        self.client.post("/login", data={
            "email": "test@bowiestate.edu", "password": "password123"})
        # Act: try to create an event as a student
        response = self.client.post("/events/new", data={
            "title": "Should Fail", "location": "Bowie State",
            "starts_at": "2027-01-10T18:00", "capacity": "10",
            "category": "Social"})
        # Assert: a student gets 403 Forbidden
        self.assertEqual(response.status_code, 403)
