"""Database models. User matches the abstract User class in the UML."""
from datetime import datetime, timezone

from werkzeug.security import check_password_hash, generate_password_hash

from cems import db

STUDENT = "student"
ORGANIZER = "organizer"
ADMIN = "admin"
ROLES = (STUDENT, ORGANIZER, ADMIN)

# Event approval states (Requirements FR7).
EVENT_PENDING = "pending"
EVENT_APPROVED = "approved"
EVENT_REJECTED = "rejected"
EVENT_STATUSES = (EVENT_PENDING, EVENT_APPROVED, EVENT_REJECTED)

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
    # Admins can disable an account (FR8). Disabled users cannot log in.
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    registrations = db.relationship(
        "Registration", back_populates="user", cascade="all, delete-orphan"
    )

    def set_password(self, password: str) -> None:
        """Store only a salted hash, never the plain-text password."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


class Event(db.Model):
    """A campus event. One organizer creates it; many students may register."""

    __tablename__ = "events"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False, default="")
    starts_at = db.Column(db.DateTime, nullable=False, index=True)
    location = db.Column(db.String(200), nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    category = db.Column(db.String(50), nullable=False, default="Other")
    organizer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    # New events start as "pending" (FR7). An admin approves them before
    # they appear in the public event list; rejected events stay hidden.
    status = db.Column(db.String(20), nullable=False, default=EVENT_PENDING)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    organizer = db.relationship("User", backref="organized_events")
    registrations = db.relationship(
        "Registration", back_populates="event", cascade="all, delete-orphan"
    )

    @property
    def registered_count(self):
        """How many students are currently registered (FR7: capacity check)."""
        return len(self.registrations)

    @property
    def spots_left(self):
        return max(0, self.capacity - self.registered_count)

    @property
    def is_full(self):
        return self.registered_count >= self.capacity

    def is_registered(self, user_id):
        return any(r.user_id == user_id for r in self.registrations)

    def __repr__(self) -> str:
        return f"<Event {self.title} ({self.starts_at})>"


class Registration(db.Model):
    """One student's RSVP for one event (FR4). The unique constraint means
    a student can only register once per event, even if they click twice."""

    __tablename__ = "registrations"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id"), nullable=False)
    # Attendance check-in (FR10). A registration starts unchecked;
    # checking in records when it happened, and undo clears both fields.
    checked_in = db.Column(db.Boolean, nullable=False, default=False)
    checked_in_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    user = db.relationship("User", back_populates="registrations")
    event = db.relationship("Event", back_populates="registrations")

    __table_args__ = (
        db.UniqueConstraint("user_id", "event_id", name="uq_user_event"),
    )

    def __repr__(self) -> str:
        return f"<Registration user={self.user_id} event={self.event_id}>"
