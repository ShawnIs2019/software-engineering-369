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

## Project layout

- `run.py` &mdash; starts the development server (`python run.py`)
- `cems/` &mdash; the Flask package; the application factory lives in `cems/__init__.py`
- `cems/auth.py` &mdash; registration, login, logout, and the dashboard
- `cems/models.py` &mdash; database models (users, and later events and registrations)
- `cems/templates/` &mdash; HTML pages, Bowie State black and gold, mobile-friendly
- `test_auth.py` &mdash; tests for registration and login
