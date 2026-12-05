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

## Project layout

- `run.py` &mdash; starts the development server (`python run.py`)
- `cems/` &mdash; the Flask package; the application factory lives in `cems/__init__.py`
- `cems/auth.py` &mdash; registration, login, logout, and the dashboard
- `cems/events.py` &mdash; event browsing and management
- `cems/models.py` &mdash; database models (users, events, and later registrations)
- `cems/templates/` &mdash; HTML pages, Bowie State black and gold, mobile-friendly
- `test_auth.py`, `test_events.py` &mdash; tests for auth and events
