# CLAUDE.md — RaktSetu Project Instructions

## Project Overview
RaktSetu is a blood bank inventory and emergency donor network web application designed for a college DBMS + Web development project. It runs on a Python Flask backend connected to an Oracle 21c Database using custom triggers, stored procedures, and sequences.

## Build and Run Commands

### 1. Dependency Installation
Install required packages using pip:
```bash
pip install -r requirements.txt
```

### 2. Database Schema Setup
Execute the following scripts in sequence inside Oracle SQL Developer:
1. `database/schema.sql` (Creates sequences, tables, indexes, and BLOODTYPE reference data)
2. `database/trigger.sql` (Creates critical stock alert trigger)
3. `database/procedure.sql` (Creates MatchDonorsToRequest matching procedure)

### 3. Database Seeding
To populate the database with mock records and structurally valid, working Werkzeug-hashed passwords (password: `Password@123`), run:
```bash
python seed.py
```

### 4. Running the Application
Start the Flask development server (runs locally on port 5000):
```bash
python app.py
```

---

## Code Guidelines and Standards
- **Database Rules**: Only use Oracle-compatible SQL standard keywords (e.g. `VARCHAR2`, `NUMBER`, `SYSDATE`, `MERGE`, `RETURNING INTO`). Do not replace Oracle with MySQL, PostgreSQL, SQLite, Firebase, etc.
- **Delimiter-Safe Match Checks**: Always use comma-wrapped checks `',' || compatible_with || ','` against `',' || blood_type || ','` to prevent false positive matches like `B+` matching inside `AB+`.
- **Connection Cleanup**: Every database request must release connections inside `try/finally` blocks to prevent connection pooling leaks.
- **Frontend Stack**: Use Bootstrap 5 as the primary framework with Tailwind CSS classes added selectively. Disable Tailwind's CSS Reset (preflight: false) inside the Play CDN configuration to prevent layout styling collisions.
- **Flask Session Rules**: Always check session roles (`donor`, `hospital`, `admin`) using standard Python function decorators (`@donor_required`, `@hospital_required`, `@admin_required`) to secure pages.
- **Styling Vibe**: Modern Outfit Google Font, custom glassmorphism borders (`.glass-card`), high-end blood-red color accents, card shadows, micro-animations, and animated KPI numeric counters.
