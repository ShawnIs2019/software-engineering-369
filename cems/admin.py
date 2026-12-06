"""Admin approval queue for events, and admin user management.

Functional requirements covered here (Requirements.pdf):
  FR7  admins approve or reject newly submitted events before they
       go public.
  FR8  admins manage user accounts (view, disable, delete, change role).
"""
from functools import wraps

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for

from cems import db
from cems.auth import login_required
from cems.models import (
    ADMIN,
    EVENT_APPROVED,
    EVENT_PENDING,
    EVENT_REJECTED,
    ROLES,
    Event,
    User,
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


def _admin_count():
    return User.query.filter_by(role=ADMIN, is_active=True).count()


def _is_last_admin(user):
    """True if this user is the only active admin left."""
    return user.role == ADMIN and _admin_count() <= 1


@admin_bp.route("/")
@login_required
@admin_required
def admin_home():
    return redirect(url_for("admin.approval_queue"))


# --- Event approval (FR7) -------------------------------------------------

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


# --- User management (FR8) ------------------------------------------------

@admin_bp.route("/users")
@login_required
@admin_required
def manage_users():
    users = User.query.order_by(User.name).all()
    return render_template("admin/users.html", users=users, roles=ROLES)


@admin_bp.route("/users/<int:user_id>/role", methods=["POST"])
@login_required
@admin_required
def change_role(user_id):
    user = User.query.get_or_404(user_id)
    new_role = request.form.get("role", "").strip()
    if new_role not in ROLES:
        flash("Choose a valid role.", "error")
        return redirect(url_for("admin.manage_users"))
    if user.id == session.get("user_id"):
        flash("You cannot change your own role.", "error")
        return redirect(url_for("admin.manage_users"))
    if _is_last_admin(user) and new_role != ADMIN:
        flash("You cannot demote the last admin.", "error")
        return redirect(url_for("admin.manage_users"))
    user.role = new_role
    db.session.commit()
    flash(f"{user.name} is now a {new_role}.", "success")
    return redirect(url_for("admin.manage_users"))


@admin_bp.route("/users/<int:user_id>/disable", methods=["POST"])
@login_required
@admin_required
def disable_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == session.get("user_id"):
        flash("You cannot disable your own account.", "error")
        return redirect(url_for("admin.manage_users"))
    if _is_last_admin(user):
        flash("You cannot disable the last admin.", "error")
        return redirect(url_for("admin.manage_users"))
    user.is_active = False
    db.session.commit()
    flash(f"{user.name}'s account has been disabled.", "success")
    return redirect(url_for("admin.manage_users"))


@admin_bp.route("/users/<int:user_id>/enable", methods=["POST"])
@login_required
@admin_required
def enable_user(user_id):
    user = User.query.get_or_404(user_id)
    user.is_active = True
    db.session.commit()
    flash(f"{user.name}'s account has been enabled.", "success")
    return redirect(url_for("admin.manage_users"))


@admin_bp.route("/users/<int:user_id>/delete", methods=["POST"])
@login_required
@admin_required
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == session.get("user_id"):
        flash("You cannot delete your own account.", "error")
        return redirect(url_for("admin.manage_users"))
    if _is_last_admin(user):
        flash("You cannot delete the last admin.", "error")
        return redirect(url_for("admin.manage_users"))
    if Event.query.filter_by(organizer_id=user.id).first() is not None:
        # Deleting them would leave their events without an organizer.
        flash(
            "That user has organized events. Delete or reassign "
            "those events first.",
            "error",
        )
        return redirect(url_for("admin.manage_users"))
    db.session.delete(user)
    db.session.commit()
    flash(f"{user.name}'s account has been deleted.", "success")
    return redirect(url_for("admin.manage_users"))
