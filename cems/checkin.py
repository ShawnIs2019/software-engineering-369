"""Attendance check-in at an event.

Functional requirement covered here (Requirements.pdf):
  FR10  organizers mark attendance at an event (check-in).

Only the event's organizer or an admin can check people in.
Checking in twice does nothing the second time (idempotent), and
undo clears the check-in so a mistake can be fixed.
"""
from datetime import datetime, timezone

from flask import Blueprint, abort, flash, redirect, render_template, session, url_for

from cems import db
from cems.auth import login_required
from cems.events import can_manage_event
from cems.models import Event, Registration

checkin_bp = Blueprint("checkin", __name__)


@checkin_bp.route("/events/<int:event_id>/check-in")
@login_required
def check_in_page(event_id):
    event = Event.query.get_or_404(event_id)
    if not can_manage_event(session["user_id"], session.get("role"), event):
        abort(403)
    registrations = (
        Registration.query.filter_by(event_id=event.id)
        .order_by(Registration.created_at)
        .all()
    )
    checked_in_count = sum(1 for r in registrations if r.checked_in)
    return render_template(
        "checkin/checkin.html",
        event=event,
        registrations=registrations,
        checked_in_count=checked_in_count,
    )


@checkin_bp.route("/events/<int:event_id>/check-in/<int:registration_id>", methods=["POST"])
@login_required
def check_in(event_id, registration_id):
    event = Event.query.get_or_404(event_id)
    if not can_manage_event(session["user_id"], session.get("role"), event):
        abort(403)
    registration = Registration.query.filter_by(
        id=registration_id, event_id=event.id
    ).first_or_404()
    if not registration.checked_in:
        registration.checked_in = True
        registration.checked_in_at = datetime.now(timezone.utc)
        db.session.commit()
        flash(f"{registration.user.name} is checked in.", "success")
    return redirect(url_for("checkin.check_in_page", event_id=event.id))


@checkin_bp.route(
    "/events/<int:event_id>/check-in/<int:registration_id>/undo", methods=["POST"]
)
@login_required
def undo_check_in(event_id, registration_id):
    event = Event.query.get_or_404(event_id)
    if not can_manage_event(session["user_id"], session.get("role"), event):
        abort(403)
    registration = Registration.query.filter_by(
        id=registration_id, event_id=event.id
    ).first_or_404()
    registration.checked_in = False
    registration.checked_in_at = None
    db.session.commit()
    flash(f"{registration.user.name}'s check-in was undone.", "success")
    return redirect(url_for("checkin.check_in_page", event_id=event.id))
