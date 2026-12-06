"""Registration confirmation messages (Requirements FR9).

This is an email-ready stub: `build_registration_confirmation`
returns the subject and body a confirmation email would use, but
nothing here sends email and no email credentials are needed.
The RSVP route flashes that same message in the app, so the
confirmation a student sees today is the message an email sender
would send later — wiring up real sending is just a matter of
passing this dict to a mailer instead of flashing it.
"""


def build_registration_confirmation(user, event):
    """Build the confirmation for one registration.

    Returns {"subject": ..., "body": ...}. `user` and `event` are
    the User and Event models from cems/models.py.
    """
    when = event.starts_at.strftime("%A, %B %d, %Y at %I:%M %p")
    return {
        "subject": f"You're registered for {event.title}",
        "body": (
            f"Hi {user.name},\n\n"
            f"You're registered for {event.title} on {when} "
            f"at {event.location}.\n\n"
            "This is your confirmation — see My Events for your list.\n\n"
            "Campus Event Management System — Bowie State University"
        ),
    }


def notify_registration(user, event):
    """Return the confirmation message for a registration.

    Kept separate from the route so a future mailer can call this
    one function and send the same text by email.
    """
    return build_registration_confirmation(user, event)
