-- ============================================================
-- RaktSetu — Sample Seed Data
-- Oracle 21c
-- ============================================================
-- Populates the database with realistic sample data for
-- demonstration and testing:
--   * 3 Hospitals in Bengaluru
--   * 24 Blood inventory records (8 per hospital)
--   * 10 Donors with diverse blood types
--   * 2 Emergency blood requests
--   * Automated donor matching and notifications
--
-- PASSWORD NOTE:
-- All sample accounts use a structurally valid password hash
-- in Werkzeug pbkdf2:sha256 format. These hashes will NOT
-- validate against any password because the digest is synthetic.
-- To log in with sample accounts:
--   Option 1: Run seed.py (created in Phase 2) to regenerate
--             all accounts with real Werkzeug-hashed passwords
--   Option 2: Register new accounts through the web interface
-- Intended password for all sample accounts: Password@123
--
-- PREREQUISITE: Run schema.sql, trigger.sql, and procedure.sql
-- before running this script.
--
-- FIX APPLIED: Uses RETURNING INTO for all primary keys instead
-- of hardcoded IDs, ensuring correctness regardless of sequence
-- starting values.
-- ============================================================

DECLARE
    -- Structurally valid pbkdf2 hash (will be replaced by seed.py
    -- with real Werkzeug hashes for working login)
    v_pwd VARCHAR2(255) := 'pbkdf2:sha256:600000$RktSetuSeed2026X$' ||
        'e3b0c44298fc1c149afbf4c8996fb924' ||
        '27ae41e4649b934ca495991b7852b855';

    -- Hospital IDs
    v_h1 NUMBER;
    v_h2 NUMBER;
    v_h3 NUMBER;

    -- Donor IDs
    v_d1  NUMBER;
    v_d2  NUMBER;
    v_d3  NUMBER;
    v_d4  NUMBER;
    v_d5  NUMBER;
    v_d6  NUMBER;
    v_d7  NUMBER;
    v_d8  NUMBER;
    v_d9  NUMBER;
    v_d10 NUMBER;

    -- Request IDs
    v_r1 NUMBER;
    v_r2 NUMBER;

BEGIN

    -- ========================================================
    -- HOSPITALS — 3 hospitals in Bengaluru
    -- ========================================================

    INSERT INTO HOSPITAL (
        hospital_id, name, city, phone, email,
        address, password_hash, created_at
    ) VALUES (
        HOSPITAL_SEQ.NEXTVAL,
        'Apollo Hospital Bengaluru',
        'Bengaluru',
        '9876501234',
        'apollo.blr@hospital.com',
        'Bannerghatta Road, Bengaluru - 560076',
        v_pwd,
        SYSDATE
    ) RETURNING hospital_id INTO v_h1;

    INSERT INTO HOSPITAL (
        hospital_id, name, city, phone, email,
        address, password_hash, created_at
    ) VALUES (
        HOSPITAL_SEQ.NEXTVAL,
        'Manipal Hospital',
        'Bengaluru',
        '9876502345',
        'manipal.blr@hospital.com',
        'HAL Old Airport Road, Bengaluru - 560017',
        v_pwd,
        SYSDATE
    ) RETURNING hospital_id INTO v_h2;

    INSERT INTO HOSPITAL (
        hospital_id, name, city, phone, email,
        address, password_hash, created_at
    ) VALUES (
        HOSPITAL_SEQ.NEXTVAL,
        'St. John Medical College',
        'Bengaluru',
        '9876503456',
        'stjohns@hospital.com',
        'Sarjapur Road, Bengaluru - 560034',
        v_pwd,
        SYSDATE
    ) RETURNING hospital_id INTO v_h3;


    -- ========================================================
    -- BLOOD INVENTORY — 8 types per hospital (24 rows total)
    -- Some types are intentionally set below critical_level
    -- to demonstrate the alert trigger on future UPDATEs.
    -- ========================================================

    -- Apollo Hospital (v_h1): A+ critical (2), O+ critical (1), AB- low (3)
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h1, 'A+',  2,  5, SYSDATE, SYSDATE + 30);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h1, 'A-',  15, 5, SYSDATE, SYSDATE + 30);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h1, 'B+',  8,  5, SYSDATE, SYSDATE + 30);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h1, 'B-',  20, 5, SYSDATE, SYSDATE + 30);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h1, 'O+',  1,  5, SYSDATE, SYSDATE + 30);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h1, 'O-',  12, 5, SYSDATE, SYSDATE + 30);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h1, 'AB+', 25, 5, SYSDATE, SYSDATE + 30);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h1, 'AB-', 3,  5, SYSDATE, SYSDATE + 30);

    -- Manipal Hospital (v_h2): B- critical (2), O- critical (3)
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h2, 'A+',  18, 5, SYSDATE, SYSDATE + 28);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h2, 'A-',  7,  5, SYSDATE, SYSDATE + 28);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h2, 'B+',  22, 5, SYSDATE, SYSDATE + 28);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h2, 'B-',  2,  5, SYSDATE, SYSDATE + 28);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h2, 'O+',  14, 5, SYSDATE, SYSDATE + 28);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h2, 'O-',  3,  5, SYSDATE, SYSDATE + 28);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h2, 'AB+', 10, 5, SYSDATE, SYSDATE + 28);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h2, 'AB-', 6,  5, SYSDATE, SYSDATE + 28);

    -- St. John Medical (v_h3): A- critical (4), AB+ critical (1)
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h3, 'A+',  11, 5, SYSDATE, SYSDATE + 25);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h3, 'A-',  4,  5, SYSDATE, SYSDATE + 25);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h3, 'B+',  16, 5, SYSDATE, SYSDATE + 25);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h3, 'B-',  9,  5, SYSDATE, SYSDATE + 25);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h3, 'O+',  20, 5, SYSDATE, SYSDATE + 25);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h3, 'O-',  7,  5, SYSDATE, SYSDATE + 25);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h3, 'AB+', 1,  5, SYSDATE, SYSDATE + 25);
    INSERT INTO BLOODINVENTORY (inventory_id, hospital_id, blood_type, units_available, critical_level, last_updated, expiry_date)
    VALUES (INVENTORY_SEQ.NEXTVAL, v_h3, 'AB-', 13, 5, SYSDATE, SYSDATE + 25);


    -- ========================================================
    -- DONORS — 10 donors in Bengaluru with diverse blood types
    -- ========================================================

    INSERT INTO DONOR (
        donor_id, name, blood_type, phone, city, email,
        password_hash, last_donated, is_available, created_at
    ) VALUES (
        DONOR_SEQ.NEXTVAL, 'Rahul Sharma', 'O+', '9845001234',
        'Bengaluru', 'rahul@email.com', v_pwd,
        SYSDATE - 100, 1, SYSDATE
    ) RETURNING donor_id INTO v_d1;

    INSERT INTO DONOR (
        donor_id, name, blood_type, phone, city, email,
        password_hash, last_donated, is_available, created_at
    ) VALUES (
        DONOR_SEQ.NEXTVAL, 'Priya Nair', 'A+', '9845002345',
        'Bengaluru', 'priya@email.com', v_pwd,
        NULL, 1, SYSDATE
    ) RETURNING donor_id INTO v_d2;

    INSERT INTO DONOR (
        donor_id, name, blood_type, phone, city, email,
        password_hash, last_donated, is_available, created_at
    ) VALUES (
        DONOR_SEQ.NEXTVAL, 'Suresh Kumar', 'B+', '9845003456',
        'Bengaluru', 'suresh@email.com', v_pwd,
        SYSDATE - 95, 1, SYSDATE
    ) RETURNING donor_id INTO v_d3;

    INSERT INTO DONOR (
        donor_id, name, blood_type, phone, city, email,
        password_hash, last_donated, is_available, created_at
    ) VALUES (
        DONOR_SEQ.NEXTVAL, 'Anjali Reddy', 'O-', '9845004567',
        'Bengaluru', 'anjali@email.com', v_pwd,
        NULL, 1, SYSDATE
    ) RETURNING donor_id INTO v_d4;

    INSERT INTO DONOR (
        donor_id, name, blood_type, phone, city, email,
        password_hash, last_donated, is_available, created_at
    ) VALUES (
        DONOR_SEQ.NEXTVAL, 'Vikram Patel', 'AB+', '9845005678',
        'Bengaluru', 'vikram@email.com', v_pwd,
        SYSDATE - 200, 1, SYSDATE
    ) RETURNING donor_id INTO v_d5;

    INSERT INTO DONOR (
        donor_id, name, blood_type, phone, city, email,
        password_hash, last_donated, is_available, created_at
    ) VALUES (
        DONOR_SEQ.NEXTVAL, 'Meera Iyer', 'A-', '9845006789',
        'Bengaluru', 'meera@email.com', v_pwd,
        SYSDATE - 120, 1, SYSDATE
    ) RETURNING donor_id INTO v_d6;

    INSERT INTO DONOR (
        donor_id, name, blood_type, phone, city, email,
        password_hash, last_donated, is_available, created_at
    ) VALUES (
        DONOR_SEQ.NEXTVAL, 'Arjun Desai', 'B-', '9845007890',
        'Bengaluru', 'arjun@email.com', v_pwd,
        NULL, 1, SYSDATE
    ) RETURNING donor_id INTO v_d7;

    INSERT INTO DONOR (
        donor_id, name, blood_type, phone, city, email,
        password_hash, last_donated, is_available, created_at
    ) VALUES (
        DONOR_SEQ.NEXTVAL, 'Kavitha Rao', 'O+', '9845008901',
        'Bengaluru', 'kavitha@email.com', v_pwd,
        SYSDATE - 150, 1, SYSDATE
    ) RETURNING donor_id INTO v_d8;

    INSERT INTO DONOR (
        donor_id, name, blood_type, phone, city, email,
        password_hash, last_donated, is_available, created_at
    ) VALUES (
        DONOR_SEQ.NEXTVAL, 'Deepak Joshi', 'AB-', '9845009012',
        'Bengaluru', 'deepak@email.com', v_pwd,
        NULL, 1, SYSDATE
    ) RETURNING donor_id INTO v_d9;

    INSERT INTO DONOR (
        donor_id, name, blood_type, phone, city, email,
        password_hash, last_donated, is_available, created_at
    ) VALUES (
        DONOR_SEQ.NEXTVAL, 'Sneha Kulkarni', 'A+', '9845010123',
        'Bengaluru', 'sneha@email.com', v_pwd,
        SYSDATE - 180, 1, SYSDATE
    ) RETURNING donor_id INTO v_d10;


    -- ========================================================
    -- EMERGENCY REQUESTS — 2 open requests
    -- ========================================================

    -- Critical O+ request from Apollo Hospital
    INSERT INTO REQUEST (
        request_id, hospital_id, blood_type, units_needed,
        units_fulfilled, urgency, status, requested_on
    ) VALUES (
        REQUEST_SEQ.NEXTVAL, v_h1, 'O+', 5,
        0, 'Critical', 'Open', SYSDATE
    ) RETURNING request_id INTO v_r1;

    -- High priority A+ request from Manipal Hospital
    INSERT INTO REQUEST (
        request_id, hospital_id, blood_type, units_needed,
        units_fulfilled, urgency, status, requested_on
    ) VALUES (
        REQUEST_SEQ.NEXTVAL, v_h2, 'A+', 3,
        0, 'High', 'Open', SYSDATE - 0.1
    ) RETURNING request_id INTO v_r2;

    -- Commit base data before running procedures
    COMMIT;


    -- ========================================================
    -- DONOR MATCHING — Run stored procedure for both requests
    -- This creates MATCH_TABLE entries and NOTIFICATION records
    -- for all compatible donors in the same city
    -- ========================================================

    MatchDonorsToRequest(v_r1);
    MatchDonorsToRequest(v_r2);

    DBMS_OUTPUT.PUT_LINE('Seed data inserted successfully.');
    DBMS_OUTPUT.PUT_LINE('  Hospitals: 3');
    DBMS_OUTPUT.PUT_LINE('  Inventory rows: 24');
    DBMS_OUTPUT.PUT_LINE('  Donors: 10');
    DBMS_OUTPUT.PUT_LINE('  Requests: 2');
    DBMS_OUTPUT.PUT_LINE('  Matching and notifications: Complete');

END;
/

-- ============================================================
-- Seed data complete.
-- The database is now populated and ready for the Flask app.
-- ============================================================
