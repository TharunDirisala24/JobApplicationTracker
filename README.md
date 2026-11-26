# Job Application Tracking System

## Requirements
- Python 3.10+
- MySQL Server
- VS Code (recommended)

## Setup (Windows PowerShell)

1. Extract the ZIP and open this folder in VS Code.
2. Create and activate a virtual environment:

   ```powershell
   py -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal, then activate again.

3. Install packages:

   ```powershell
   python -m pip install -r requirements.txt
   ```

4. Open MySQL Workbench or the MySQL command line. Run the complete contents of `database.sql`.
5. Copy `.env.example` to a new file named `.env`. Add your actual MySQL username and password. Do not share your `.env` file.
6. Start the app:

   ```powershell
   python app.py
   ```

7. Open http://127.0.0.1:5000 in your browser, register, and log in.

## Main routes
- `/register` - create account
- `/login` - sign in
- `/dashboard` - statistics and recent activity
- `/applications` - search, filter, edit and delete applications
- `/applications/add` - add a job application
- `/interviews` - add and view interview schedules

## Notes
- Each account sees only its own applications and interviews.
- Passwords are stored as Werkzeug password hashes, not plain text.
- SQL queries use parameterized values.
- This is a learning/portfolio starter. Before public deployment, add CSRF protection, HTTPS, production server configuration, rate limiting, and stronger secret management.
