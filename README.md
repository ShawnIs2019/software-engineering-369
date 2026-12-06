# software-engineering-369

Campus Event Management System (CEMS) for Bowie State University &mdash; a Flask web app where students browse and register for campus events, organizers create and manage events, and admins approve events and manage users.

## How to run (local development)

1. Create a virtual environment and install the dependencies:

   ```
   python -m venv .venv
   source .venv/bin/activate        # macOS / Linux
   .venv\Scripts\activate          # Windows
   pip install -r requirements.txt
   ```

2. Start the development server:

   ```
   python run.py
   ```

3. Open <http://127.0.0.1:5000> in your browser. SQLite is used by default (a `cems.db` file is created next to `run.py`); set the `DATABASE_URL` environment variable to use PostgreSQL instead.

4. Run the tests:

   ```
   python -m unittest discover -v
   ```

## Events

- Browse upcoming events at `/events`, and filter them by keyword, category, or date.
- Organizers (and admins) can create, edit, and delete their own events from the site. Students can browse but cannot create events.
- Self-registration always creates a student account. To make a test account an organizer, use the Python shell:

  ```
  python
  >>> from cems import create_app, db
  >>> from cems.models import User
  >>> app = create_app()
  >>> with app.app_context():
  ...     user = User.query.filter_by(email="you@bowiestate.edu").first()
  ...     user.role = "organizer"
  ...     db.session.commit()
  ```

## Admin approval

- New events start as **pending**. They do not appear in the public event list, and students cannot register for them, until an admin approves them.
- Admins review submissions at **/admin/events**, where pending events are listed first, and approve or reject each one. The organizer can view their own pending event; anyone else gets a 404.
- Editing a rejected event resubmits it as pending.
- Admins can also see the approval status of their own events on their dashboard.

## Admin user management

- Admins manage users at **/admin/users**: see every account, change a user's role, disable an account, or delete it.
- Disabled accounts cannot log in, and any session they had open is ended.
- You cannot change, disable, or delete your own account, or remove the last admin. A user who has organized events cannot be deleted until those events are deleted or reassigned first.

## Attendance check-in

- Organizers (and admins) can check in registered attendees at **/events/<id>/check-in**, or from the **Check in** link on the event page and the attendees list.
- The page shows how many people are checked in out of how many registered. Checking in twice does nothing the second time, and **Undo check-in** clears a mistake.
- Registration confirmations come from `cems/notifications.py`, which builds the subject and body an email would use. No email is sent yet — the same message is shown in the app for now.

## RSVP

- Log in, open an event, and click **Register for this event**. You will see a confirmation message, and the event page will show "You're registered".
- Your registered events are listed at **My Events** (`/my-events`), where you can also cancel a registration.
- Capacity is enforced: once an event is full, nobody else can register, and a student cannot register twice for the same event.
- Organizers can see who registered for their events at **View attendees** on the event page (`/events/<id>/attendees`).

## Project layout

- `run.py` &mdash; starts the development server (`python run.py`)
- `cems/` &mdash; the Flask package; the application factory lives in `cems/__init__.py`
- `cems/auth.py` &mdash; registration, login, logout, and the dashboard
- `cems/admin.py` &mdash; admin approval queue for events, and user management
- `cems/events.py` &mdash; event browsing and management
- `cems/rsvp.py` &mdash; event registration, my-events, and attendee lists
- `cems/checkin.py` &mdash; attendance check-in at events
- `cems/notifications.py` &mdash; registration confirmation message (email-ready, no sending yet)
- `cems/models.py` &mdash; database models (users, events, registrations)
- `cems/templates/` &mdash; HTML pages, Bowie State black and gold, mobile-friendly
- `test_auth.py`, `test_events.py`, `test_rsvp.py`, `test_admin_approval.py`, `test_admin_users.py`, `test_checkin.py` &mdash; tests for auth, events, RSVP, admin approval, user management, and check-in
