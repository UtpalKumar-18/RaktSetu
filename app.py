import os
from functools import wraps
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import timedelta
import config

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "raktsetu_super_secret_key_2026")
app.jinja_env.globals.update(hasattr=hasattr)

# Hardcoded Admin Credentials
ADMIN_EMAIL = "admin@raktsetu.com"
# Admin password is "Admin@123". Hash is generated once at startup.
ADMIN_PASSWORD_HASH = generate_password_hash("Admin@123")

# ==============================================================================
# DECORATORS FOR AUTHENTICATION
# ==============================================================================
def donor_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'role' not in session or session['role'] != 'donor' or 'donor_id' not in session:
            flash("Please log in as a donor to access this page.", "warning")
            return redirect(url_for('donor_login'))
        return f(*args, **kwargs)
    return decorated_function

def hospital_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'role' not in session or session['role'] != 'hospital' or 'hospital_id' not in session:
            flash("Please log in as a hospital to access this page.", "warning")
            return redirect(url_for('hospital_login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'role' not in session or session['role'] != 'admin':
            flash("Please log in as an administrator to access this page.", "warning")
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

# Helper to fetch dictionary-like rows from Oracle cursors
def fetch_all_dict(cursor):
    if not cursor.description:
        return []
    columns = [col[0].lower() for col in cursor.description]
    results = []
    for row in cursor.fetchall():
        processed_row = [val.read() if hasattr(val, 'read') else val for val in row]
        results.append(dict(zip(columns, processed_row)))
    return results

def fetch_one_dict(cursor):
    if not cursor.description:
        return None
    row = cursor.fetchone()
    if row:
        columns = [col[0].lower() for col in cursor.description]
        processed_row = [val.read() if hasattr(val, 'read') else val for val in row]
        return dict(zip(columns, processed_row))
    return None

# ==============================================================================
# DONATION COMPLETION LOGIC
# ==============================================================================
def process_donation_completion(cursor, donation_id):
    """
    Common transaction logic to mark a donation as completed.
    Updates donation status, donor last_donated, blood inventory, and request.
    """
    # 1. Fetch donation details
    cursor.execute(
        """
        SELECT d.donation_id, d.donor_id, d.hospital_id, d.request_id, d.units, d.status,
               dn.blood_type
        FROM   DONATION d
        JOIN   DONOR dn ON d.donor_id = dn.donor_id
        WHERE  d.donation_id = :don_id
        """,
        {"don_id": donation_id}
    )
    donation = fetch_one_dict(cursor)
    if not donation:
        return False, "Donation record not found."
    
    if donation["status"] == "Completed":
        return True, "Donation was already marked as completed."

    # 2. Update donation status
    cursor.execute(
        "UPDATE DONATION SET status = 'Completed' WHERE donation_id = :don_id",
        {"don_id": donation_id}
    )

    # 3. Update Donor last_donated date
    cursor.execute(
        "UPDATE DONOR SET last_donated = SYSDATE WHERE donor_id = :d_id",
        {"d_id": donation["donor_id"]}
    )

    # 4. Merge/update hospital blood inventory
    # Adds units to inventory, creating the inventory row if it doesn't exist
    cursor.execute(
        """
        MERGE INTO BLOODINVENTORY target
        USING (SELECT :h_id AS hospital_id, :b_type AS blood_type FROM dual) source
        ON (target.hospital_id = source.hospital_id AND target.blood_type = source.blood_type)
        WHEN MATCHED THEN
            UPDATE SET target.units_available = target.units_available + :units, 
                       target.last_updated = SYSDATE
        WHEN NOT MATCHED THEN
            INSERT (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated)
            VALUES (INVENTORY_SEQ.NEXTVAL, source.hospital_id, source.blood_type, :units, 5, SYSDATE)
        """,
        {
            "h_id": donation["hospital_id"],
            "b_type": donation["blood_type"],
            "units": donation["units"]
        }
    )

    # 5. If associated with a request, update request fulfillment
    if donation["request_id"]:
        # Update units_fulfilled and status
        cursor.execute(
            """
            UPDATE REQUEST
            SET    units_fulfilled = units_fulfilled + :units,
                   status = CASE 
                              WHEN units_fulfilled + :units >= units_needed THEN 'Fulfilled' 
                              ELSE 'Partially Fulfilled' 
                            END
            WHERE  request_id = :req_id
            """,
            {
                "units": donation["units"],
                "req_id": donation["request_id"]
            }
        )

    return True, "Donation successfully completed."

# ==============================================================================
# PUBLIC ROUTES
# ==============================================================================
@app.route('/')
def index():
    conn = None
    recent_requests = []
    stats = {"donors": 0, "hospitals": 0, "donations": 0, "lives_saved": 0}
    try:
        conn = config.get_db_connection()
        cursor = conn.cursor()
        
        # 1. Fetch KPIs
        cursor.execute("SELECT COUNT(*) FROM DONOR")
        stats["donors"] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM HOSPITAL")
        stats["hospitals"] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM DONATION WHERE status = 'Completed'")
        stats["donations"] = cursor.fetchone()[0]
        
        cursor.execute("SELECT NVL(SUM(units), 0) FROM DONATION WHERE status = 'Completed'")
        completed_units = cursor.fetchone()[0]
        stats["lives_saved"] = completed_units * 3

        # 2. Fetch recent emergency requests
        cursor.execute(
            """
            SELECT * FROM (
                SELECT r.request_id, r.blood_type, r.units_needed, r.units_fulfilled, 
                       r.urgency, r.status, r.requested_on, h.name as hospital_name, h.city
                FROM   REQUEST r
                JOIN   HOSPITAL h ON r.hospital_id = h.hospital_id
                WHERE  r.status IN ('Open', 'Partially Fulfilled')
                ORDER BY r.requested_on DESC
            ) WHERE ROWNUM <= 3
            """
        )
        recent_requests = fetch_all_dict(cursor)
        cursor.close()
    except Exception as e:
        print(f"Error loading landing page data: {e}")
    finally:
        if conn:
            conn.close()

    return render_template('index.html', stats=stats, recent_requests=recent_requests)

@app.route('/emergency')
def emergency():
    conn = None
    requests_list = []
    city_filter = request.args.get('city', '').strip()
    blood_filter = request.args.get('blood_type', '').strip()
    
    try:
        conn = config.get_db_connection()
        cursor = conn.cursor()
        
        query = """
            SELECT r.request_id, r.blood_type, r.units_needed, r.units_fulfilled, 
                   r.urgency, r.status, r.requested_on, h.name as hospital_name, h.city
            FROM   REQUEST r
            JOIN   HOSPITAL h ON r.hospital_id = h.hospital_id
            WHERE  r.status IN ('Open', 'Partially Fulfilled')
        """
        params = {}
        
        if city_filter:
            query += " AND UPPER(h.city) = UPPER(:city)"
            params["city"] = city_filter
            
        if blood_filter:
            query += " AND r.blood_type = :blood_type"
            params["blood_type"] = blood_filter
            
        query += " ORDER BY r.requested_on DESC"
        
        cursor.execute(query, params)
        requests_list = fetch_all_dict(cursor)
        cursor.close()
    except Exception as e:
        flash("Unable to load emergency board.", "danger")
        print(f"Emergency board error: {e}")
    finally:
        if conn:
            conn.close()
            
    # Check if donor is logged in to match blood compatibility on the template
    donor_blood_type = None
    if session.get('role') == 'donor' and session.get('donor_id'):
        try:
            conn = config.get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT blood_type FROM DONOR WHERE donor_id = :id", {"id": session['donor_id']})
            res = cursor.fetchone()
            if res:
                donor_blood_type = res[0]
            cursor.close()
        except Exception as e:
            print(f"Error fetching donor blood type: {e}")
        finally:
            if conn:
                conn.close()

    return render_template(
        'emergency.html', 
        requests=requests_list, 
        selected_city=city_filter, 
        selected_blood=blood_filter,
        donor_blood_type=donor_blood_type
    )

@app.route('/api/stats')
def api_stats():
    conn = None
    stats = {"donors": 0, "hospitals": 0, "donations": 0, "lives_saved": 0}
    try:
        conn = config.get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM DONOR")
        stats["donors"] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM HOSPITAL")
        stats["hospitals"] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM DONATION WHERE status = 'Completed'")
        stats["donations"] = cursor.fetchone()[0]

        cursor.execute("SELECT NVL(SUM(units), 0) FROM DONATION WHERE status = 'Completed'")
        completed_units = cursor.fetchone()[0]
        stats["lives_saved"] = completed_units * 3
        cursor.close()
        return jsonify(stats)
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if conn:
            conn.close()

@app.route('/api/health')
def api_health():
    conn = None
    try:
        conn = config.get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT 'OK' FROM dual")
        res = cursor.fetchone()[0]
        cursor.close()
        return jsonify({"status": "healthy", "database": "connected", "response": res})
    except Exception as e:
        return jsonify({"status": "unhealthy", "database": "disconnected", "error": str(e)}), 500
    finally:
        if conn:
            conn.close()

# ==============================================================================
# DONOR ROUTES
# ==============================================================================
@app.route('/donor/register', methods=['GET', 'POST'])
def donor_register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        password = request.form.get('password')
        blood_type = request.form.get('blood_type')
        city = request.form.get('city', '').strip()

        if not (name and email and phone and password and blood_type and city):
            flash("All fields are required.", "danger")
            return redirect(url_for('donor_register'))

        pwd_hash = generate_password_hash(password)
        conn = None
        try:
            conn = config.get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO DONOR (donor_id, name, blood_type, phone, city, email, password_hash, is_available)
                VALUES (DONOR_SEQ.NEXTVAL, :name, :b_type, :phone, :city, :email, :pwd_hash, 1)
                """,
                {
                    "name": name,
                    "b_type": blood_type,
                    "phone": phone,
                    "city": city,
                    "email": email,
                    "pwd_hash": pwd_hash
                }
            )
            conn.commit()
            cursor.close()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for('donor_login'))
        except Exception as e:
            if conn:
                conn.rollback()
            # Handle unique constraints (phone/email)
            err_msg = str(e)
            if "unique constraint" in err_msg.lower() or "ora-00001" in err_msg.lower():
                flash("Email or phone number already registered.", "danger")
            else:
                flash(f"An error occurred: {err_msg}", "danger")
            print(f"Donor registration error: {e}")
        finally:
            if conn:
                conn.close()

    return render_template('donor/register.html')

@app.route('/donor/login', methods=['GET', 'POST'])
def donor_login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password')

        if not (email and password):
            flash("Please provide both email and password.", "danger")
            return redirect(url_for('donor_login'))

        conn = None
        try:
            conn = config.get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT donor_id, name, password_hash FROM DONOR WHERE email = :email",
                {"email": email}
            )
            donor = fetch_one_dict(cursor)
            cursor.close()
            
            if donor and check_password_hash(donor['password_hash'], password):
                session.clear()
                session['donor_id'] = donor['donor_id']
                session['name'] = donor['name']
                session['role'] = 'donor'
                flash(f"Welcome back, {donor['name']}!", "success")
                return redirect(url_for('donor_dashboard'))
            else:
                flash("Invalid email or password.", "danger")
        except Exception as e:
            flash("An error occurred during login.", "danger")
            print(f"Donor login error: {e}")
        finally:
            if conn:
                conn.close()

    return render_template('donor/login.html')

@app.route('/donor/dashboard')
@donor_required
def donor_dashboard():
    conn = None
    donor_info = {}
    notifications = []
    donations = []
    stats = {"donations_count": 0, "total_units": 0, "lives_saved": 0}
    
    try:
        conn = config.get_db_connection()
        cursor = conn.cursor()
        
        # 1. Get donor details
        cursor.execute(
            "SELECT donor_id, name, blood_type, phone, city, email, last_donated, is_available FROM DONOR WHERE donor_id = :id",
            {"id": session['donor_id']}
        )
        donor_info = fetch_one_dict(cursor)

        # 2. Get unread notification count
        cursor.execute(
            "SELECT COUNT(*) FROM NOTIFICATION WHERE donor_id = :id AND is_read = 0",
            {"id": session['donor_id']}
        )
        stats["unread_notifications"] = cursor.fetchone()[0]

        # 3. Get recent matched requests via MATCH_TABLE
        cursor.execute(
            """
            SELECT m.match_id, m.match_status, m.match_date, r.blood_type, r.urgency, r.status as req_status,
                   h.name as hospital_name, h.city
            FROM   MATCH_TABLE m
            JOIN   REQUEST r ON m.request_id = r.request_id
            JOIN   HOSPITAL h ON r.hospital_id = h.hospital_id
            WHERE  m.donor_id = :d_id
            ORDER BY m.match_date DESC
            """,
            {"d_id": session['donor_id']}
        )
        matches = fetch_all_dict(cursor)

        # 4. Get donor donation history
        cursor.execute(
            """
            SELECT d.donation_id, d.donation_date, d.units, d.status, h.name as hospital_name
            FROM   DONATION d
            JOIN   HOSPITAL h ON d.hospital_id = h.hospital_id
            WHERE  d.donor_id = :d_id
            ORDER BY d.donation_date DESC
            """,
            {"d_id": session['donor_id']}
        )
        donations = fetch_all_dict(cursor)

        # 5. Calculate donor-specific stats
        cursor.execute(
            "SELECT COUNT(*), NVL(SUM(units), 0) FROM DONATION WHERE donor_id = :d_id AND status = 'Completed'",
            {"d_id": session['donor_id']}
        )
        res = cursor.fetchone()
        stats["donations_count"] = res[0]
        stats["total_units"] = res[1]
        stats["lives_saved"] = res[1] * 3

        cursor.close()
    except Exception as e:
        flash("Unable to load dashboard data.", "danger")
        print(f"Donor dashboard error: {e}")
    finally:
        if conn:
            conn.close()

    return render_template(
        'donor/dashboard.html', 
        donor=donor_info, 
        matches=matches, 
        donations=donations, 
        stats=stats
    )

@app.route('/donor/notifications')
@donor_required
def donor_notifications():
    conn = None
    notifications_list = []
    try:
        conn = config.get_db_connection()
        cursor = conn.cursor()
        
        # 1. Fetch all notifications
        cursor.execute(
            """
            SELECT n.notif_id, n.message, n.sent_at, n.is_read, n.notif_type, n.request_id,
                   (SELECT match_id FROM MATCH_TABLE WHERE request_id = n.request_id AND donor_id = n.donor_id AND ROWNUM = 1) as match_id
            FROM   NOTIFICATION n
            WHERE  n.donor_id = :d_id
            ORDER BY n.sent_at DESC
            """,
            {"d_id": session['donor_id']}
        )
        notifications_list = fetch_all_dict(cursor)
        
        # 2. Mark all as read
        cursor.execute(
            "UPDATE NOTIFICATION SET is_read = 1 WHERE donor_id = :d_id AND is_read = 0",
            {"d_id": session['donor_id']}
        )
        conn.commit()
        cursor.close()
    except Exception as e:
        flash("Could not fetch notifications.", "danger")
        print(f"Notifications fetch error: {e}")
    finally:
        if conn:
            conn.close()

    return render_template('donor/notifications.html', notifications=notifications_list)

@app.route('/donor/respond/<int:match_id>', methods=['POST'])
@donor_required
def donor_respond(match_id):
    action = request.form.get('action') # 'accept' or 'decline'
    if action not in ['accept', 'decline']:
        flash("Invalid response action.", "danger")
        return redirect(url_for('donor_dashboard'))

    conn = None
    try:
        conn = config.get_db_connection()
        cursor = conn.cursor()
        
        # Verify the match belongs to the logged-in donor and is still 'Notified'
        cursor.execute(
            """
            SELECT m.match_id, m.request_id, m.match_status, r.hospital_id, r.blood_type, d.name as donor_name
            FROM   MATCH_TABLE m
            JOIN   REQUEST r ON m.request_id = r.request_id
            JOIN   DONOR d ON m.donor_id = d.donor_id
            WHERE  m.match_id = :m_id AND m.donor_id = :d_id
            """,
            {"m_id": match_id, "d_id": session['donor_id']}
        )
        match = fetch_one_dict(cursor)
        
        if not match:
            flash("Match request not found or unauthorized.", "danger")
            return redirect(url_for('donor_dashboard'))
            
        if match["match_status"] != "Notified":
            flash(f"This request has already been {match['match_status'].lower()}.", "info")
            return redirect(url_for('donor_dashboard'))

        if action == 'accept':
            # Update Match Table status and response
            cursor.execute(
                """
                UPDATE MATCH_TABLE 
                SET    match_status = 'Accepted', donor_response = 'accept', response_date = SYSDATE 
                WHERE  match_id = :m_id
                """,
                {"m_id": match_id}
            )

            # Insert Donation schedule record
            cursor.execute(
                """
                INSERT INTO DONATION (donation_id, donor_id, hospital_id, request_id, donation_date, units, status)
                VALUES (DONATION_SEQ.NEXTVAL, :d_id, :h_id, :r_id, SYSDATE + 1, 1, 'Scheduled')
                """,
                {
                    "d_id": session['donor_id'],
                    "h_id": match["hospital_id"],
                    "r_id": match["request_id"]
                }
            )
            
            # Send notification message to the hospital (via a system log or alert, wait, hospitals check their dashboard.
            # We can create a notification for the hospital? But notifications table is only linked to donor.
            # In RaktSetu, notifications are mainly for donors, hospitals view accepted matches on dashboard).
            flash("Thank you! You have accepted the donation request. A donation has been scheduled.", "success")
        else:
            # Decline match request
            cursor.execute(
                """
                UPDATE MATCH_TABLE 
                SET    match_status = 'Declined', donor_response = 'decline', response_date = SYSDATE 
                WHERE  match_id = :m_id
                """,
                {"m_id": match_id}
            )
            flash("You have declined the request.", "info")

        conn.commit()
        cursor.close()
    except Exception as e:
        if conn:
            conn.rollback()
        flash("Error submitting response.", "danger")
        print(f"Donor response error: {e}")
    finally:
        if conn:
            conn.close()

    return redirect(url_for('donor_dashboard'))

@app.route('/donor/volunteer/<int:request_id>', methods=['POST'])
@donor_required
def donor_volunteer(request_id):
    conn = None
    try:
        conn = config.get_db_connection()
        cursor = conn.cursor()
        
        # 1. Fetch request details
        cursor.execute(
            """
            SELECT r.request_id, r.hospital_id, r.blood_type, r.status, h.city
            FROM   REQUEST r
            JOIN   HOSPITAL h ON r.hospital_id = h.hospital_id
            WHERE  r.request_id = :r_id AND r.status IN ('Open', 'Partially Fulfilled')
            """,
            {"r_id": request_id}
        )
        request_obj = fetch_one_dict(cursor)
        
        if not request_obj:
            flash("Active request not found.", "danger")
            return redirect(url_for('emergency'))

        # Check donor eligibility
        cursor.execute(
            "SELECT blood_type, city, last_donated, is_available FROM DONOR WHERE donor_id = :d_id",
            {"d_id": session['donor_id']}
        )
        donor = fetch_one_dict(cursor)
        
        if not donor["is_available"]:
            flash("You are currently marked as unavailable for donations.", "warning")
            return redirect(url_for('emergency'))
            
        if donor["last_donated"] and donor["last_donated"] > datetime.now() - timedelta(days=90):
            flash("You must wait 90 days between donations. You are not eligible yet.", "warning")
            return redirect(url_for('emergency'))

        # Check blood type compatibility
        cursor.execute(
            "SELECT compatible_with FROM BLOODTYPE WHERE type_name = :bt",
            {"bt": donor["blood_type"]}
        )
        comp_res = cursor.fetchone()
        if not comp_res:
            flash("Compatibility error.", "danger")
            return redirect(url_for('emergency'))
            
        comp_str = comp_res[0]
        # Match using wrapped comma logic
        if f",{request_obj['blood_type']}," not in f",{comp_str},":
            flash("Your blood type is not compatible with this request.", "danger")
            return redirect(url_for('emergency'))

        # 2. Check if already matched
        cursor.execute(
            "SELECT match_id, match_status FROM MATCH_TABLE WHERE request_id = :r_id AND donor_id = :d_id",
            {"r_id": request_id, "d_id": session['donor_id']}
        )
        existing_match = fetch_one_dict(cursor)
        
        if existing_match:
            if existing_match["match_status"] == "Accepted":
                flash("You have already scheduled a donation for this request.", "info")
            elif existing_match["match_status"] == "Notified":
                # Let's auto-accept it
                cursor.execute(
                    "UPDATE MATCH_TABLE SET match_status = 'Accepted', donor_response = 'accept', response_date = SYSDATE WHERE match_id = :m_id",
                    {"m_id": existing_match["match_id"]}
                )
                cursor.execute(
                    "INSERT INTO DONATION (donation_id, donor_id, hospital_id, request_id, donation_date, units, status) VALUES (DONATION_SEQ.NEXTVAL, :d_id, :h_id, :r_id, SYSDATE + 1, 1, 'Scheduled')",
                    {"d_id": session['donor_id'], "h_id": request_obj["hospital_id"], "r_id": request_id}
                )
                conn.commit()
                flash("Thank you for volunteering! A donation has been scheduled.", "success")
            else:
                flash(f"You cannot volunteer. Previous match status: {existing_match['match_status'].lower()}", "warning")
            return redirect(url_for('donor_dashboard'))

        # 3. Create new Match entry with 'Accepted' status
        cursor.execute(
            """
            INSERT INTO MATCH_TABLE (match_id, request_id, donor_id, match_date, match_status, response_date, donor_response)
            VALUES (MATCH_SEQ.NEXTVAL, :r_id, :d_id, SYSDATE, 'Accepted', SYSDATE, 'accept')
            """,
            {"r_id": request_id, "d_id": session['donor_id']}
        )

        # 4. Create donation scheduled record
        cursor.execute(
            """
            INSERT INTO DONATION (donation_id, donor_id, hospital_id, request_id, donation_date, units, status)
            VALUES (DONATION_SEQ.NEXTVAL, :d_id, :h_id, :r_id, SYSDATE + 1, 1, 'Scheduled')
            """,
            {"d_id": session['donor_id'], "h_id": request_obj["hospital_id"], "r_id": request_id}
        )

        conn.commit()
        cursor.close()
        flash("Thank you for volunteering! Your donation has been scheduled.", "success")
    except Exception as e:
        if conn:
            conn.rollback()
        flash("An error occurred while volunteering.", "danger")
        print(f"Donor volunteer error: {e}")
    finally:
        if conn:
            conn.close()

    return redirect(url_for('donor_dashboard'))

@app.route('/donor/availability/toggle', methods=['POST'])
@donor_required
def donor_toggle_availability():
    conn = None
    try:
        conn = config.get_db_connection()
        cursor = conn.cursor()
        
        # Get current state
        cursor.execute("SELECT is_available FROM DONOR WHERE donor_id = :id", {"id": session['donor_id']})
        curr_state = cursor.fetchone()[0]
        
        # Toggle
        new_state = 0 if curr_state == 1 else 1
        cursor.execute(
            "UPDATE DONOR SET is_available = :state WHERE donor_id = :id",
            {"state": new_state, "id": session['donor_id']}
        )
        conn.commit()
        cursor.close()
        return jsonify({"success": True, "new_state": new_state})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
    finally:
        if conn:
            conn.close()

@app.route('/donor/donation/<int:donation_id>/complete', methods=['POST'])
@donor_required
def donor_donation_complete(donation_id):
    conn = None
    try:
        conn = config.get_db_connection()
        cursor = conn.cursor()
        
        # Verify the donation belongs to the logged-in donor
        cursor.execute(
            "SELECT donor_id, status FROM DONATION WHERE donation_id = :don_id",
            {"don_id": donation_id}
        )
        donation = fetch_one_dict(cursor)
        
        if not donation or donation["donor_id"] != session['donor_id']:
            flash("Donation record not found or unauthorized.", "danger")
            return redirect(url_for('donor_dashboard'))
            
        if donation["status"] == "Completed":
            flash("This donation is already completed.", "info")
            return redirect(url_for('donor_dashboard'))
            
        # Process completion
        success, msg = process_donation_completion(cursor, donation_id)
        if success:
            conn.commit()
            flash("Donation marked as completed. Thank you for your contribution!", "success")
        else:
            flash(msg, "danger")
            
        cursor.close()
    except Exception as e:
        if conn:
            conn.rollback()
        flash("An error occurred marking donation as complete.", "danger")
        print(f"Donor donation complete error: {e}")
    finally:
        if conn:
            conn.close()

    return redirect(url_for('donor_dashboard'))

@app.route('/donor/logout')
def donor_logout():
    session.clear()
    flash("You have successfully logged out.", "success")
    return redirect(url_for('index'))

# ==============================================================================
# HOSPITAL ROUTES
# ==============================================================================
@app.route('/hospital/register', methods=['GET', 'POST'])
def hospital_register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        password = request.form.get('password')
        address = request.form.get('address', '').strip()
        city = request.form.get('city', '').strip()

        if not (name and email and phone and password and address and city):
            flash("All fields are required.", "danger")
            return redirect(url_for('hospital_register'))

        pwd_hash = generate_password_hash(password)
        conn = None
        try:
            conn = config.get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO HOSPITAL (hospital_id, name, city, phone, email, address, password_hash)
                VALUES (HOSPITAL_SEQ.NEXTVAL, :name, :city, :phone, :email, :address, :pwd_hash)
                """,
                {
                    "name": name,
                    "city": city,
                    "phone": phone,
                    "email": email,
                    "address": address,
                    "pwd_hash": pwd_hash
                }
            )
            conn.commit()
            cursor.close()
            flash("Hospital registration successful! Please log in.", "success")
            return redirect(url_for('hospital_login'))
        except Exception as e:
            if conn:
                conn.rollback()
            err_msg = str(e)
            if "unique constraint" in err_msg.lower() or "ora-00001" in err_msg.lower():
                flash("Hospital email already registered.", "danger")
            else:
                flash(f"An error occurred: {err_msg}", "danger")
            print(f"Hospital registration error: {e}")
        finally:
            if conn:
                conn.close()

    return render_template('hospital/register.html')

@app.route('/hospital/login', methods=['GET', 'POST'])
def hospital_login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password')

        if not (email and password):
            flash("Please provide email and password.", "danger")
            return redirect(url_for('hospital_login'))

        conn = None
        try:
            conn = config.get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT hospital_id, name, password_hash FROM HOSPITAL WHERE email = :email",
                {"email": email}
            )
            hospital = fetch_one_dict(cursor)
            cursor.close()

            if hospital and check_password_hash(hospital['password_hash'], password):
                session.clear()
                session['hospital_id'] = hospital['hospital_id']
                session['name'] = hospital['name']
                session['role'] = 'hospital'
                flash(f"Welcome back, {hospital['name']}!", "success")
                return redirect(url_for('hospital_dashboard'))
            else:
                flash("Invalid email or password.", "danger")
        except Exception as e:
            flash("An error occurred during login.", "danger")
            print(f"Hospital login error: {e}")
        finally:
            if conn:
                conn.close()

    return render_template('hospital/login.html')

@app.route('/hospital/dashboard')
@hospital_required
def hospital_dashboard():
    conn = None
    inventory = []
    requests_raised = []
    donations = []
    
    try:
        conn = config.get_db_connection()
        cursor = conn.cursor()
        
        # 1. Fetch Hospital inventory
        cursor.execute(
            """
            SELECT inventory_id, blood_type, units_available, critical_level, last_updated
            FROM   BLOODINVENTORY
            WHERE  hospital_id = :h_id
            ORDER BY blood_type
            """,
            {"h_id": session['hospital_id']}
        )
        inventory = fetch_all_dict(cursor)

        # 2. Fetch hospital emergency requests
        cursor.execute(
            """
            SELECT request_id, blood_type, units_needed, units_fulfilled, urgency, status, requested_on
            FROM   REQUEST
            WHERE  hospital_id = :h_id
            ORDER BY requested_on DESC
            """,
            {"h_id": session['hospital_id']}
        )
        requests_raised = fetch_all_dict(cursor)

        # 3. Fetch scheduled or completed donations
        cursor.execute(
            """
            SELECT d.donation_id, d.donation_date, d.units, d.status, dn.name as donor_name, dn.blood_type
            FROM   DONATION d
            JOIN   DONOR dn ON d.donor_id = dn.donor_id
            WHERE  d.hospital_id = :h_id
            ORDER BY d.donation_date DESC
            """,
            {"h_id": session['hospital_id']}
        )
        donations = fetch_all_dict(cursor)

        cursor.close()
    except Exception as e:
        flash("Unable to load hospital dashboard data.", "danger")
        print(f"Hospital dashboard error: {e}")
    finally:
        if conn:
            conn.close()

    return render_template(
        'hospital/dashboard.html', 
        inventory=inventory, 
        requests=requests_raised, 
        donations=donations
    )

@app.route('/hospital/inventory/update', methods=['POST'])
@hospital_required
def hospital_inventory_update():
    blood_type = request.form.get('blood_type')
    units = request.form.get('units')
    critical_level = request.form.get('critical_level', 5)

    if not (blood_type and units):
        flash("Blood type and units are required.", "danger")
        return redirect(url_for('hospital_dashboard'))

    try:
        units_num = int(units)
        crit_num = int(critical_level)
    except ValueError:
        flash("Units and critical level must be numbers.", "danger")
        return redirect(url_for('hospital_dashboard'))

    conn = None
    try:
        conn = config.get_db_connection()
        cursor = conn.cursor()
        
        # Merge statement: update if exists, insert if new
        # Note: the trigger critical_inventory_alert will fire after this operation
        cursor.execute(
            """
            MERGE INTO BLOODINVENTORY target
            USING (SELECT :h_id AS hospital_id, :b_type AS blood_type FROM dual) source
            ON (target.hospital_id = source.hospital_id AND target.blood_type = source.blood_type)
            WHEN MATCHED THEN
                UPDATE SET target.units_available = :units, 
                           target.critical_level = :crit,
                           target.last_updated = SYSDATE
            WHEN NOT MATCHED THEN
                INSERT (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated)
                VALUES (INVENTORY_SEQ.NEXTVAL, source.hospital_id, source.blood_type, :units, :crit, SYSDATE)
            """,
            {
                "h_id": session['hospital_id'],
                "b_type": blood_type,
                "units": units_num,
                "crit": crit_num
            }
        )
        
        conn.commit()
        cursor.close()
        flash(f"Inventory for {blood_type} successfully updated to {units_num} units.", "success")
    except Exception as e:
        if conn:
            conn.rollback()
        flash("Failed to update inventory.", "danger")
        print(f"Inventory update error: {e}")
    finally:
        if conn:
            conn.close()

    return redirect(url_for('hospital_dashboard'))

@app.route('/hospital/request/new', methods=['GET', 'POST'])
@hospital_required
def hospital_request_new():
    if request.method == 'POST':
        blood_type = request.form.get('blood_type')
        units_needed = request.form.get('units_needed')
        urgency = request.form.get('urgency', 'Normal')

        if not (blood_type and units_needed):
            flash("All fields are required.", "danger")
            return redirect(url_for('hospital_request_new'))

        try:
            units_num = int(units_needed)
            if units_num <= 0:
                raise ValueError()
        except ValueError:
            flash("Units needed must be a positive integer.", "danger")
            return redirect(url_for('hospital_request_new'))

        conn = None
        try:
            conn = config.get_db_connection()
            cursor = conn.cursor()
            
            # 1. Insert Request
            id_var = cursor.var(int)
            cursor.execute(
                """
                INSERT INTO REQUEST (request_id, hospital_id, blood_type, units_needed, units_fulfilled, urgency, status)
                VALUES (REQUEST_SEQ.NEXTVAL, :h_id, :b_type, :units, 0, :urgency, 'Open')
                RETURNING request_id INTO :id
                """,
                {
                    "h_id": session['hospital_id'],
                    "b_type": blood_type,
                    "units": units_num,
                    "urgency": urgency,
                    "id": id_var
                }
            )
            request_id = id_var.getvalue()[0]

            # Commit request insertion before calling the stored procedure,
            # so the procedure can find the request in database.
            conn.commit()

            # 2. Run MatchDonorsToRequest Stored Procedure
            cursor.callproc("MatchDonorsToRequest", [request_id])
            conn.commit()
            
            cursor.close()
            flash("Emergency request successfully raised! Matched donors have been notified.", "success")
            return redirect(url_for('hospital_dashboard'))
        except Exception as e:
            if conn:
                conn.rollback()
            flash(f"An error occurred raising the request: {e}", "danger")
            print(f"New request error: {e}")
        finally:
            if conn:
                conn.close()

    return render_template('hospital/request.html')

@app.route('/hospital/donation/<int:donation_id>/complete', methods=['POST'])
@hospital_required
def hospital_donation_complete(donation_id):
    conn = None
    try:
        conn = config.get_db_connection()
        cursor = conn.cursor()
        
        # Verify the donation is directed to the logged-in hospital
        cursor.execute(
            "SELECT hospital_id, status FROM DONATION WHERE donation_id = :don_id",
            {"don_id": donation_id}
        )
        donation = fetch_one_dict(cursor)
        
        if not donation or donation["hospital_id"] != session['hospital_id']:
            flash("Donation record not found or unauthorized.", "danger")
            return redirect(url_for('hospital_dashboard'))
            
        if donation["status"] == "Completed":
            flash("This donation is already marked as completed.", "info")
            return redirect(url_for('hospital_dashboard'))
            
        # Process completion
        success, msg = process_donation_completion(cursor, donation_id)
        if success:
            conn.commit()
            flash("Donation confirmed and blood inventory updated.", "success")
        else:
            flash(msg, "danger")
            
        cursor.close()
    except Exception as e:
        if conn:
            conn.rollback()
        flash("An error occurred confirming the donation.", "danger")
        print(f"Hospital donation complete error: {e}")
    finally:
        if conn:
            conn.close()

    return redirect(url_for('hospital_dashboard'))

@app.route('/hospital/logout')
def hospital_logout():
    session.clear()
    flash("You have successfully logged out.", "success")
    return redirect(url_for('index'))

# ==============================================================================
# ADMIN ROUTES
# ==============================================================================
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password')

        if email == ADMIN_EMAIL and check_password_hash(ADMIN_PASSWORD_HASH, password):
            session.clear()
            session['name'] = "System Administrator"
            session['role'] = 'admin'
            flash("Admin login successful!", "success")
            return redirect(url_for('admin_dashboard'))
        else:
            flash("Invalid administrator credentials.", "danger")

    return render_template('admin/login.html')

@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    conn = None
    kpis = {"donors": 0, "hospitals": 0, "active_requests": 0, "total_donations": 0}
    alerts = []
    recent_activity = []
    chart_data = []
    
    try:
        conn = config.get_db_connection()
        cursor = conn.cursor()
        
        # 1. Fetch KPIs
        cursor.execute("SELECT COUNT(*) FROM DONOR")
        kpis["donors"] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM HOSPITAL")
        kpis["hospitals"] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM REQUEST WHERE status IN ('Open', 'Partially Fulfilled')")
        kpis["active_requests"] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM DONATION WHERE status = 'Completed'")
        kpis["total_donations"] = cursor.fetchone()[0]

        # 2. Fetch System Critical Inventory Alerts
        cursor.execute(
            """
            SELECT * FROM (
                SELECT n.notif_id, n.message, n.sent_at, d.name as donor_name
                FROM   NOTIFICATION n
                LEFT JOIN DONOR d ON n.donor_id = d.donor_id
                WHERE  n.notif_type = 'critical_alert'
                ORDER BY n.sent_at DESC
            ) WHERE ROWNUM <= 8
            """
        )
        alerts = fetch_all_dict(cursor)

        # 3. Fetch Recent System Activity (combination of matches, requests, and completions)
        cursor.execute(
            """
            SELECT * FROM (
                SELECT 'Request Raised' as activity_type, r.requested_on as activity_date,
                       'Hospital ' || h.name || ' requested ' || r.units_needed || ' units of ' || r.blood_type as details
                FROM   REQUEST r
                JOIN   HOSPITAL h ON r.hospital_id = h.hospital_id
                UNION ALL
                SELECT 'Donation Scheduled' as activity_type, d.donation_date as activity_date,
                       'Donor ' || dn.name || ' scheduled to donate to ' || h.name as details
                FROM   DONATION d
                JOIN   DONOR dn ON d.donor_id = dn.donor_id
                JOIN   HOSPITAL h ON d.hospital_id = h.hospital_id
                WHERE  d.status = 'Scheduled'
                UNION ALL
                SELECT 'Donation Completed' as activity_type, d.donation_date as activity_date,
                       'Donor ' || dn.name || ' completed donation at ' || h.name as details
                FROM   DONATION d
                JOIN   DONOR dn ON d.donor_id = dn.donor_id
                JOIN   HOSPITAL h ON d.hospital_id = h.hospital_id
                WHERE  d.status = 'Completed'
                ORDER BY activity_date DESC
            ) WHERE ROWNUM <= 10
            """
        )
        recent_activity = fetch_all_dict(cursor)

        # 4. Fetch blood inventory breakdown by type across all hospitals (for visual bar charts)
        cursor.execute(
            """
            SELECT blood_type, SUM(units_available) as total_units
            FROM   BLOODINVENTORY
            GROUP BY blood_type
            ORDER BY blood_type
            """
        )
        chart_data = fetch_all_dict(cursor)
        
        cursor.close()
    except Exception as e:
        flash("Could not compile admin metrics.", "danger")
        print(f"Admin dashboard compile error: {e}")
    finally:
        if conn:
            conn.close()

    return render_template(
        'admin/dashboard.html', 
        kpis=kpis, 
        alerts=alerts, 
        activity=recent_activity,
        chart_data=chart_data
    )

# ==============================================================================
# AJAX ENDPOINTS
# ==============================================================================
@app.route('/api/notifications/count')
def api_notifications_count():
    if 'role' not in session or session['role'] != 'donor' or 'donor_id' not in session:
        return jsonify({"count": 0, "status": "unauthorized"}), 401
        
    conn = None
    try:
        conn = config.get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT COUNT(*) FROM NOTIFICATION WHERE donor_id = :id AND is_read = 0",
            {"id": session['donor_id']}
        )
        count = cursor.fetchone()[0]
        cursor.close()
        return jsonify({"count": count, "status": "ok"})
    except Exception as e:
        return jsonify({"error": str(e), "status": "error"}), 500
    finally:
        if conn:
            conn.close()

if __name__ == '__main__':
    # Start the Flask app
    app.run(host='0.0.0.0', port=5000, debug=True)
