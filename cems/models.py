"""Database models. User matches the abstract User class in the UML."""
from datetime import datetime, timezone

from werkzeug.security import check_password_hash, generate_password_hash

from cems import db

STUDENT = "student"
ORGANIZER = "organizer"
ADMIN = "admin"
ROLES = (STUDENT, ORGANIZER, ADMIN)

# Event categories students can filter by (Requirements FR3).
CATEGORIES = (
    "Academic",
    "Arts & Culture",
    "Career",
    "Club / Organization",
    "Social",
    "Sports",
    "Workshop",
    "Other",
)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default=STUDENT)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    def set_password(self, password: str) -> None:
        """Store only a salted hash, never the plain-text password."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


class Event(db.Model):
    """A campus event. One organizer creates it; many students may register (PR: RSVP)."""

    __tablename__ = "events"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    starts_at = db.Column(db.DateTime, nullable=False, index=True)
    location = db.Column(db.String(200), nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    category = db.Column(db.String(50), nullable=False, default="Other")
    organizer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    # "approved" for now, so every event an organizer creates is public.
    # Admin approval (FR7) will use this same column in a later PR.
    status = db.Column(db.String(20), nullable=False, default="approved")
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    organizer = db.relationship("User", backref="organized_events")

    def __repr__(self) -> str:
        return f"<Event {self.title} ({self.starts_at})>"
