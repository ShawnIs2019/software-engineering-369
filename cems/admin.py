"""Admin approval queue for events.

Functional requirement covered here (Requirements.pdf):
  FR7  admins approve or reject newly submitted events before they
       go public.

New events are created with status "pending" (see cems/models.py).
Only approved events appear in the public list at /events, and only
an admin can change an event's status here.
"""
from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, session, url_for

from cems import db
from cems.auth import login_required
from cems.models import (
    ADMIN,
    EVENT_APPROVED,
    EVENT_PENDING,
    EVENT_REJECTED,
    Event,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def admin_required(view):
    """Only admins may use these routes (FR7 / FR8)."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("role") != ADMIN:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


@admin_bp.route("/")
@login_required
@admin_required
def admin_home():
    return redirect(url_for("admin.approval_queue"))


@admin_bp.route("/events")
@login_required
@admin_required
def approval_queue():
    """All events, pending first, so an admin can review new submissions."""
    events = Event.query.order_by(Event.starts_at).all()
    status_order = {EVENT_PENDING: 0, EVENT_APPROVED: 1, EVENT_REJECTED: 2}
    events.sort(key=lambda event: status_order.get(event.status, 3))
    return render_template("admin/events.html", events=events)


@admin_bp.route("/events/<int:event_id>/approve", methods=["POST"])
@login_required
@admin_required
def approve_event(event_id):
    event = Event.query.get_or_404(event_id)
    event.status = EVENT_APPROVED
    db.session.commit()
    flash(f'"{event.title}" has been approved and is now public.', "success")
    return redirect(url_for("admin.approval_queue"))


@admin_bp.route("/events/<int:event_id>/reject", methods=["POST"])
@login_required
@admin_required
def reject_event(event_id):
    event = Event.query.get_or_404(event_id)
    event.status = EVENT_REJECTED
    db.session.commit()
    flash(f'"{event.title}" has been rejected and will not be listed.', "success")
    return redirect(url_for("admin.approval_queue"))
