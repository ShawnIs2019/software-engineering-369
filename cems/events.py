"""Event browsing, creation, editing and deletion.

Functional requirements covered here (Requirements.pdf):
  FR2  organizers create / edit / delete events
  FR3  students browse, search and filter events by date, category, keyword
  FR7  new events are pending until an admin approves them
"""
from datetime import datetime, time, timedelta
from functools import wraps

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from cems import db
from cems.auth import login_required
from cems.models import (
    ADMIN,
    CATEGORIES,
    EVENT_APPROVED,
    EVENT_PENDING,
    EVENT_REJECTED,
    ORGANIZER,
    Event,
)

events_bp = Blueprint("events", __name__)


def organizer_required(view):
    """Only organizers and admins may manage events (FR2)."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("role") not in (ORGANIZER, ADMIN):
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def can_manage_event(user_id, role, event):
    """An event may be edited/deleted by its own organizer, or by any admin."""
    return role == ADMIN or event.organizer_id == user_id


def parse_event_form(form):
    """Validate the event form. Returns (clean_data, values, errors)."""
    title = form.get("title", "").strip()
    description = form.get("description", "").strip()
    location = form.get("location", "").strip()
    category = form.get("category", "Other")
    starts_at_raw = form.get("starts_at", "").strip()
    capacity_raw = form.get("capacity", "").strip()
    errors = []

    if not title:
        errors.append("Title is required.")
    if not location:
        errors.append("Location is required.")
    if category not in CATEGORIES:
        errors.append("Choose a valid category.")

    starts_at = None
    try:
        starts_at = datetime.strptime(starts_at_raw, "%Y-%m-%dT%H:%M")
    except ValueError:
        errors.append("Enter a valid date and time.")
    if starts_at is not None and starts_at <= datetime.now():
        errors.append("The event date must be in the future.")

    try:
        capacity = int(capacity_raw)
        if capacity < 1:
            raise ValueError
    except ValueError:
        capacity = None
        errors.append("Capacity must be a whole number of at least 1.")

    data = {
        "title": title,
        "description": description,
        "location": location,
        "category": category,
        "starts_at": starts_at,
        "capacity": capacity,
    }
    values = {
        "title": title,
        "description": description,
        "location": location,
        "category": category,
        "starts_at": starts_at_raw,
        "capacity": capacity_raw,
    }
    return data, values, errors


def event_form_values(event):
    """Fill the form with an existing event (edit) or blanks (create)."""
    if event is None:
        return {
            "title": "",
            "description": "",
            "location": "",
            "category": "Social",
            "starts_at": "",
            "capacity": "",
        }
    return {
        "title": event.title,
        "description": event.description,
        "location": event.location,
        "category": event.category,
        "starts_at": event.starts_at.strftime("%Y-%m-%dT%H:%M"),
        "capacity": str(event.capacity),
    }


@events_bp.route("/events")
def list_events():
    """Browse upcoming events, with keyword / category / date filters (FR3).

    Only approved events are public (FR7).
    """
    query = Event.query.filter_by(status=EVENT_APPROVED)
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    date_raw = request.args.get("date", "").strip()

    if search:
        like = f"%{search}%"
        query = query.filter(
            (Event.title.ilike(like))
            | (Event.description.ilike(like))
            | (Event.location.ilike(like))
        )
    if category in CATEGORIES:
        query = query.filter_by(category=category)
    if date_raw:
        try:
            day = datetime.strptime(date_raw, "%Y-%m-%d").date()
            start = datetime.combine(day, time.min)
            query = query.filter(
                Event.starts_at >= start,
                Event.starts_at < start + timedelta(days=1),
            )
        except ValueError:
            flash("That date did not look right, so it was ignored.", "error")

    events = query.order_by(Event.starts_at).all()
    return render_template(
        "events/list.html",
        events=events,
        categories=CATEGORIES,
        search=search,
        category=category,
        date=date_raw,
    )


@events_bp.route("/events/<int:event_id>")
def detail(event_id):
    event = Event.query.get_or_404(event_id)
    user_id = session.get("user_id")
    can_manage = user_id is not None and can_manage_event(
        user_id, session.get("role"), event
    )
    # A pending or rejected event is not public (FR7): only its organizer
    # or an admin may view it, so students cannot find it by guessing a URL.
    if event.status != EVENT_APPROVED and not can_manage:
        abort(404)
    registered = user_id is not None and event.is_registered(user_id)
    return render_template(
        "events/detail.html",
        event=event,
        can_manage=can_manage,
        registered=registered,
    )


@events_bp.route("/events/new", methods=["GET", "POST"])
@login_required
@organizer_required
def new_event():
    if request.method == "POST":
        data, values, errors = parse_event_form(request.form)
        if errors:
            for message in errors:
                flash(message, "error")
            return render_template(
                "events/form.html", event=None, values=values,
                categories=CATEGORIES, heading="Create an event",
            ), 400
        # Status defaults to "pending" (FR7): an admin approves it first.
        event = Event(organizer_id=session["user_id"], **data)
        db.session.add(event)
        db.session.commit()
        flash(
            "Event submitted for approval. An admin will review it "
            "before it appears in the event list.",
            "success",
        )
        return redirect(url_for("events.detail", event_id=event.id))
    return render_template(
        "events/form.html", event=None,
        values=event_form_values(None), categories=CATEGORIES,
        heading="Create an event",
    )


@events_bp.route("/events/<int:event_id>/edit", methods=["GET", "POST"])
@login_required
def edit_event(event_id):
    event = Event.query.get_or_404(event_id)
    if not can_manage_event(session["user_id"], session.get("role"), event):
        abort(403)
    if request.method == "POST":
        data, values, errors = parse_event_form(request.form)
        if errors:
            for message in errors:
                flash(message, "error")
            return render_template(
                "events/form.html", event=event, values=values,
                categories=CATEGORIES, heading="Edit event",
            ), 400
        was_rejected = event.status == EVENT_REJECTED
        event.title = data["title"]
        event.description = data["description"]
        event.location = data["location"]
        event.category = data["category"]
        event.starts_at = data["starts_at"]
        event.capacity = data["capacity"]
        if was_rejected:
            # Editing a rejected event resubmits it for approval (FR7).
            event.status = EVENT_PENDING
        db.session.commit()
        if was_rejected:
            flash("Event updated and resubmitted for approval.", "success")
        else:
            flash("Event updated.", "success")
        return redirect(url_for("events.detail", event_id=event.id))
    return render_template(
        "events/form.html", event=event,
        values=event_form_values(event), categories=CATEGORIES,
        heading="Edit event",
    )


@events_bp.route("/events/<int:event_id>/delete", methods=["POST"])
@login_required
def delete_event(event_id):
    event = Event.query.get_or_404(event_id)
    if not can_manage_event(session["user_id"], session.get("role"), event):
        abort(403)
    db.session.delete(event)
    db.session.commit()
    flash("Event deleted.", "success")
    return redirect(url_for("events.list_events"))
