"""RSVP / registration for events.

Functional requirements covered here (Requirements.pdf):
  FR4  students register (RSVP) for an event
  FR5  students view the events they registered for
  FR6  organizers view the attendees for their events
  FR7  only approved events can be registered for
  FR9  confirmation when a student registers (in-app flash message +
       a "You're registered" state on the event page; email sending is
       a planned future feature, see the write-up)
Capacity is enforced (FR7 data-integrity rule): nobody can register
once an event is full, and the unique constraint in Registration stops
the same student registering twice.
"""
from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    session,
    url_for,
)
from sqlalchemy.exc import IntegrityError

from cems import db
from cems.auth import login_required
from cems.events import can_manage_event
from cems.models import EVENT_APPROVED, Event, Registration, User
from cems.notifications import notify_registration

rsvp_bp = Blueprint("rsvp", __name__)


@rsvp_bp.route("/events/<int:event_id>/register", methods=["POST"])
@login_required
def register_for_event(event_id):
    event = Event.query.get_or_404(event_id)
    user_id = session["user_id"]
    if event.status != EVENT_APPROVED:
        flash("This event is still waiting for approval.", "error")
        return redirect(url_for("events.detail", event_id=event.id))
    if event.is_registered(user_id):
        flash("You're already registered for this event.", "info")
        return redirect(url_for("events.detail", event_id=event.id))
    if event.is_full:
        flash("Sorry, this event is full.", "error")
        return redirect(url_for("events.detail", event_id=event.id))
    db.session.add(Registration(user_id=user_id, event_id=event.id))
    try:
        db.session.commit()
    except IntegrityError:
        # Two clicks at the same moment: the unique constraint caught it.
        db.session.rollback()
        flash("You're already registered for this event.", "info")
        return redirect(url_for("events.detail", event_id=event.id))
    # The confirmation message comes from the notifications helper
    # (FR9), so the in-app message and a future email say the same thing.
    user = db.session.get(User, user_id)
    confirmation = notify_registration(user, event)
    flash(
        f"{confirmation['subject']}. "
        "This is your confirmation — see My Events for your list.",
        "success",
    )
    return redirect(url_for("events.detail", event_id=event.id))


@rsvp_bp.route("/events/<int:event_id>/cancel", methods=["POST"])
@login_required
def cancel_registration(event_id):
    event = Event.query.get_or_404(event_id)
    registration = Registration.query.filter_by(
        user_id=session["user_id"], event_id=event.id
    ).first()
    if registration is None:
        flash("You weren't registered for this event.", "info")
    else:
        db.session.delete(registration)
        db.session.commit()
        flash(f"Your registration for {event.title} was cancelled.", "success")
    return redirect(url_for("events.detail", event_id=event.id))


@rsvp_bp.route("/my-events")
@login_required
def my_events():
    """The logged-in student's own registered events (FR5)."""
    registrations = (
        Registration.query.filter_by(user_id=session["user_id"])
        .join(Event, Registration.event_id == Event.id)
        .order_by(Event.starts_at)
        .all()
    )
    return render_template("rsvp/my_events.html", registrations=registrations)


@rsvp_bp.route("/events/<int:event_id>/attendees")
@login_required
def attendees(event_id):
    """The organizer's attendee list for one of their events (FR6)."""
    event = Event.query.get_or_404(event_id)
    if not can_manage_event(session["user_id"], session.get("role"), event):
        abort(403)
    registrations = (
        Registration.query.filter_by(event_id=event.id)
        .order_by(Registration.created_at)
        .all()
    )
    return render_template(
        "rsvp/attendees.html", event=event, registrations=registrations
    )
