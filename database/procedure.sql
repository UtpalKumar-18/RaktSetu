-- ============================================================
-- RaktSetu — Donor-to-Request Matching Procedure
-- Oracle 21c PL/SQL
-- ============================================================
-- PROCEDURE: MatchDonorsToRequest(p_request_id)
-- PURPOSE: Given an emergency blood request, finds all eligible
--          compatible donors in the same city, creates match
--          records, and sends notification to each donor.
--
-- PREREQUISITE: Run schema.sql and trigger.sql first
-- ============================================================
-- FIX APPLIED: INSTR substring collision prevention
--   Original:  INSTR(bt.compatible_with, v_blood_type)
--   Fixed:     INSTR(',' || bt.compatible_with || ',',
--                     ',' || v_blood_type || ',')
--   Reason: Prevents 'B+' from falsely matching inside 'AB+'
--
-- FIX APPLIED: Exception handling
--   Added NO_DATA_FOUND for invalid request IDs
--   Added WHEN OTHERS with ROLLBACK for safety
-- ============================================================

CREATE OR REPLACE PROCEDURE MatchDonorsToRequest(
    p_request_id IN NUMBER
) AS
    v_blood_type    VARCHAR2(5);
    v_city          VARCHAR2(100);
    v_hospital_id   NUMBER;
    v_hospital_name VARCHAR2(150);
    v_message       VARCHAR2(1000);
    v_matched       NUMBER := 0;
BEGIN
    -- Step 1: Get request details and the associated hospital info
    SELECT r.blood_type, h.city, h.hospital_id, h.name
    INTO   v_blood_type, v_city, v_hospital_id, v_hospital_name
    FROM   REQUEST r
    JOIN   HOSPITAL h ON r.hospital_id = h.hospital_id
    WHERE  r.request_id = p_request_id;

    -- Step 2: Find all eligible donors
    --   1. Blood type is compatible (donor can donate TO the needed type)
    --   2. Located in the same city as the hospital
    --   3. Currently marked as available
    --   4. Haven't donated in the last 90 days (or never donated)
    --   5. Ordered by last_donated (NULLs first = never donated = highest priority)
    FOR donor_rec IN (
        SELECT d.donor_id, d.name, d.blood_type
        FROM   DONOR d
        JOIN   BLOODTYPE bt ON bt.type_name = d.blood_type
        WHERE  INSTR(
                   ',' || bt.compatible_with || ',',
                   ',' || v_blood_type || ','
               ) > 0
          AND  d.city = v_city
          AND  d.is_available = 1
          AND  (d.last_donated IS NULL OR d.last_donated < SYSDATE - 90)
        ORDER BY d.last_donated NULLS FIRST
    ) LOOP
        -- Step 3: Create a match record linking this donor to the request
        INSERT INTO MATCH_TABLE (
            match_id, request_id, donor_id, match_date, match_status
        ) VALUES (
            MATCH_SEQ.NEXTVAL,
            p_request_id,
            donor_rec.donor_id,
            SYSDATE,
            'Notified'
        );

        -- Step 4: Build and send a notification to the donor
        v_message := 'Emergency blood request from ' || v_hospital_name ||
                     '. Blood type needed: ' || v_blood_type ||
                     '. Your type (' || donor_rec.blood_type ||
                     ') is compatible. Please donate!';

        INSERT INTO NOTIFICATION (
            notif_id, donor_id, request_id, message,
            sent_at, is_read, notif_type
        ) VALUES (
            NOTIF_SEQ.NEXTVAL,
            donor_rec.donor_id,
            p_request_id,
            v_message,
            SYSDATE,
            0,
            'request'
        );

        v_matched := v_matched + 1;
    END LOOP;

    COMMIT;
    DBMS_OUTPUT.PUT_LINE(
        v_matched || ' donors matched and notified for request #' || p_request_id
    );

EXCEPTION
    WHEN NO_DATA_FOUND THEN
        DBMS_OUTPUT.PUT_LINE(
            'Error: Request #' || p_request_id || ' not found.'
        );
        RAISE_APPLICATION_ERROR(
            -20001,
            'Request ID ' || p_request_id || ' does not exist.'
        );
    WHEN OTHERS THEN
        ROLLBACK;
        DBMS_OUTPUT.PUT_LINE(
            'Error matching donors for request #' || p_request_id ||
            ': ' || SQLERRM
        );
        RAISE;
END;
/

-- ============================================================
-- Procedure created.
-- Next: Run seed.sql to populate sample data.
-- ============================================================
