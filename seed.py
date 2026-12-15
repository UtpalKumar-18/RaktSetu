import sys
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash
from config import get_db_connection

def seed_database():
    print("Connecting to Oracle database...")
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
    except Exception as e:
        print(f"Error connecting to database: {e}")
        print("Please check your database configurations in config.py or .env")
        sys.exit(1)

    print("Connection established. Cleaning existing data...")
    try:
        # Delete data in reverse dependency order to respect FKs
        cursor.execute("DELETE FROM NOTIFICATION")
        cursor.execute("DELETE FROM MATCH_TABLE")
        cursor.execute("DELETE FROM DONATION")
        cursor.execute("DELETE FROM REQUEST")
        cursor.execute("DELETE FROM BLOODINVENTORY")
        cursor.execute("DELETE FROM HOSPITAL")
        cursor.execute("DELETE FROM DONOR")
        
        # Reset sequences if possible (or we just let them continue, NOCACHE is set)
        print("Tables cleared. Generating password hashes...")
    except Exception as e:
        print(f"Error during cleanup: {e}")
        print("Make sure the tables exist by running schema.sql first.")
        conn.close()
        sys.exit(1)

    # All seed accounts get this password
    pwd_raw = "Password@123"
    pwd_hash = generate_password_hash(pwd_raw)
    print(f"Password hash generated: {pwd_hash[:30]}...")

    hospitals = [
        {
            "name": "Apollo Hospital Bengaluru",
            "city": "Bengaluru",
            "phone": "9876501234",
            "email": "apollo.blr@hospital.com",
            "address": "Bannerghatta Road, Bengaluru - 560076"
        },
        {
            "name": "Manipal Hospital",
            "city": "Bengaluru",
            "phone": "9876502345",
            "email": "manipal.blr@hospital.com",
            "address": "HAL Old Airport Road, Bengaluru - 560017"
        },
        {
            "name": "St. John Medical College",
            "city": "Bengaluru",
            "phone": "9876503456",
            "email": "stjohns@hospital.com",
            "address": "Sarjapur Road, Bengaluru - 560034"
        }
    ]

    hospital_ids = []
    print("Seeding HOSPITALS...")
    for h in hospitals:
        id_var = cursor.var(int)
        cursor.execute(
            """
            INSERT INTO HOSPITAL (hospital_id, name, city, phone, email, address, password_hash)
            VALUES (HOSPITAL_SEQ.NEXTVAL, :name, :city, :phone, :email, :address, :pwd_hash)
            RETURNING hospital_id INTO :id
            """,
            {
                "name": h["name"],
                "city": h["city"],
                "phone": h["phone"],
                "email": h["email"],
                "address": h["address"],
                "pwd_hash": pwd_hash,
                "id": id_var
            }
        )
        hospital_ids.append(id_var.getvalue()[0])
    
    print(f"Inserted hospitals with IDs: {hospital_ids}")

    # Seed Inventory (8 types per hospital)
    # 1st Hospital: Apollo Hospital
    # 2nd Hospital: Manipal Hospital
    # 3rd Hospital: St. John Medical College
    inventory_data = [
        # Apollo Hospital (hospital_ids[0])
        (hospital_ids[0], 'A+', 2, 5, 30),
        (hospital_ids[0], 'A-', 15, 5, 30),
        (hospital_ids[0], 'B+', 8, 5, 30),
        (hospital_ids[0], 'B-', 20, 5, 30),
        (hospital_ids[0], 'O+', 1, 5, 30),
        (hospital_ids[0], 'O-', 12, 5, 30),
        (hospital_ids[0], 'AB+', 25, 5, 30),
        (hospital_ids[0], 'AB-', 3, 5, 30),
        # Manipal Hospital (hospital_ids[1])
        (hospital_ids[1], 'A+', 18, 5, 28),
        (hospital_ids[1], 'A-', 7, 5, 28),
        (hospital_ids[1], 'B+', 22, 5, 28),
        (hospital_ids[1], 'B-', 2, 5, 28),
        (hospital_ids[1], 'O+', 14, 5, 28),
        (hospital_ids[1], 'O-', 3, 5, 28),
        (hospital_ids[1], 'AB+', 10, 5, 28),
        (hospital_ids[1], 'AB-', 6, 5, 28),
        # St. John Medical (hospital_ids[2])
        (hospital_ids[2], 'A+', 11, 5, 25),
        (hospital_ids[2], 'A-', 4, 5, 25),
        (hospital_ids[2], 'B+', 16, 5, 25),
        (hospital_ids[2], 'B-', 9, 5, 25),
        (hospital_ids[2], 'O+', 20, 5, 25),
        (hospital_ids[2], 'O-', 7, 5, 25),
        (hospital_ids[2], 'AB+', 1, 5, 25),
        (hospital_ids[2], 'AB-', 13, 5, 25)
    ]

    print("Seeding BLOODINVENTORY...")
    for h_id, b_type, units, crit, expiry_offset in inventory_data:
        cursor.execute(
            """
            INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, expiry_date)
            VALUES (INVENTORY_SEQ.NEXTVAL, :h_id, :b_type, :units, :crit, SYSDATE + :offset)
            """,
            {"h_id": h_id, "b_type": b_type, "units": units, "crit": crit, "offset": expiry_offset}
        )

    # Seed Donors
    donors = [
        {"name": "Rahul Sharma", "blood_type": "O+", "phone": "9845001234", "city": "Bengaluru", "email": "rahul@email.com", "days_ago": 100, "is_available": 1},
        {"name": "Priya Nair", "blood_type": "A+", "phone": "9845002345", "city": "Bengaluru", "email": "priya@email.com", "days_ago": None, "is_available": 1},
        {"name": "Suresh Kumar", "blood_type": "B+", "phone": "9845003456", "city": "Bengaluru", "email": "suresh@email.com", "days_ago": 95, "is_available": 1},
        {"name": "Anjali Reddy", "blood_type": "O-", "phone": "9845004567", "city": "Bengaluru", "email": "anjali@email.com", "days_ago": None, "is_available": 1},
        {"name": "Vikram Patel", "blood_type": "AB+", "phone": "9845005678", "city": "Bengaluru", "email": "vikram@email.com", "days_ago": 200, "is_available": 1},
        {"name": "Meera Iyer", "blood_type": "A-", "phone": "9845006789", "city": "Bengaluru", "email": "meera@email.com", "days_ago": 120, "is_available": 1},
        {"name": "Arjun Desai", "blood_type": "B-", "phone": "9845007890", "city": "Bengaluru", "email": "arjun@email.com", "days_ago": None, "is_available": 1},
        {"name": "Kavitha Rao", "blood_type": "O+", "phone": "9845008901", "city": "Bengaluru", "email": "kavitha@email.com", "days_ago": 150, "is_available": 1},
        {"name": "Deepak Joshi", "blood_type": "AB-", "phone": "9845009012", "city": "Bengaluru", "email": "deepak@email.com", "days_ago": None, "is_available": 1},
        {"name": "Sneha Kulkarni", "blood_type": "A+", "phone": "9845101230", "city": "Bengaluru", "email": "sneha@email.com", "days_ago": 180, "is_available": 1}
    ]

    print("Seeding DONORS...")
    donor_ids = []
    for d in donors:
        id_var = cursor.var(int)
        last_donated_val = None
        if d["days_ago"] is not None:
            last_donated_val = datetime.now() - timedelta(days=d["days_ago"])
            
        cursor.execute(
            """
            INSERT INTO DONOR (donor_id, name, blood_type, phone, city, email, password_hash, last_donated, is_available)
            VALUES (DONOR_SEQ.NEXTVAL, :name, :b_type, :phone, :city, :email, :pwd_hash, :last_donated, :is_avail)
            RETURNING donor_id INTO :id
            """,
            {
                "name": d["name"],
                "b_type": d["blood_type"],
                "phone": d["phone"],
                "city": d["city"],
                "email": d["email"],
                "pwd_hash": pwd_hash,
                "last_donated": last_donated_val,
                "is_avail": d["is_available"],
                "id": id_var
            }
        )
        donor_ids.append(id_var.getvalue()[0])

    print("Seeding REQUESTS...")
    # Request 1: Critical O+ request from Apollo Hospital
    r1_var = cursor.var(int)
    cursor.execute(
        """
        INSERT INTO REQUEST (request_id, hospital_id, blood_type, units_needed, units_fulfilled, urgency, status, requested_on)
        VALUES (REQUEST_SEQ.NEXTVAL, :h_id, 'O+', 5, 0, 'Critical', 'Open', SYSDATE)
        RETURNING request_id INTO :id
        """,
        {"h_id": hospital_ids[0], "id": r1_var}
    )
    r1_id = r1_var.getvalue()[0]

    # Request 2: High priority A+ request from Manipal Hospital
    r2_var = cursor.var(int)
    cursor.execute(
        """
        INSERT INTO REQUEST (request_id, hospital_id, blood_type, units_needed, units_fulfilled, urgency, status, requested_on)
        VALUES (REQUEST_SEQ.NEXTVAL, :h_id, 'A+', 3, 0, 'High', 'Open', SYSDATE - 0.1)
        RETURNING request_id INTO :id
        """,
        {"h_id": hospital_ids[1], "id": r2_var}
    )
    r2_id = r2_var.getvalue()[0]

    print("Running MATCHING and NOTIFICATIONS via stored procedure...")
    # Call MatchDonorsToRequest for both requests
    try:
        cursor.callproc("MatchDonorsToRequest", [r1_id])
        cursor.callproc("MatchDonorsToRequest", [r2_id])
    except Exception as proc_err:
        print(f"Warning calling stored procedure MatchDonorsToRequest: {proc_err}")
        print("If procedures are not compiled yet, please run them in Oracle SQL Developer first.")

    conn.commit()
    print("Database seeding completed successfully!")
    cursor.close()
    conn.close()

if __name__ == "__main__":
    seed_database()
