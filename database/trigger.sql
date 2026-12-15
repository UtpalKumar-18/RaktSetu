-- ============================================================
-- RaktSetu — Critical Inventory Alert Trigger
-- Oracle 21c PL/SQL
-- ============================================================
-- FIRES: After UPDATE on BLOODINVENTORY
-- CONDITION: When units_available drops below critical_level
-- ACTION: Creates NOTIFICATION records for all eligible
--         compatible donors in the same city as the hospital
--
-- PREREQUISITE: Run schema.sql first
-- ============================================================
-- FIX APPLIED: INSTR substring collision prevention
--   Original:  INSTR(bt.compatible_with, :NEW.blood_type)
--   Fixed:     INSTR(',' || bt.compatible_with || ',',
--                     ',' || :NEW.blood_type || ',')
--   Reason: Prevents 'B+' from falsely matching inside 'AB+'
--           by wrapping both sides with comma delimiters.
-- ============================================================

CREATE OR REPLACE TRIGGER critical_inventory_alert
AFTER UPDATE ON BLOODINVENTORY
FOR EACH ROW
WHEN (NEW.units_available < NEW.critical_level)
DECLARE
    v_hospital_name VARCHAR2(150);
    v_city          VARCHAR2(100);
BEGIN
    -- Retrieve hospital name and city for the notification message
    SELECT name, city
    INTO   v_hospital_name, v_city
    FROM   HOSPITAL
    WHERE  hospital_id = :NEW.hospital_id;

    -- Find all eligible donors:
    --   1. Blood type is compatible (can donate TO the needed type)
    --   2. Located in the same city as the hospital
    --   3. Currently marked as available
    --   4. Haven't donated in the last 90 days (or never donated)
    FOR donor_rec IN (
        SELECT d.donor_id
        FROM   DONOR d
        JOIN   BLOODTYPE bt ON bt.type_name = d.blood_type
        WHERE  INSTR(
                   ',' || bt.compatible_with || ',',
                   ',' || :NEW.blood_type || ','
               ) > 0
          AND  d.city = v_city
          AND  d.is_available = 1
          AND  (d.last_donated IS NULL OR d.last_donated < SYSDATE - 90)
    ) LOOP
        -- Insert a critical alert notification for each matched donor
        INSERT INTO NOTIFICATION (
            notif_id, donor_id, request_id, message,
            sent_at, is_read, notif_type
        ) VALUES (
            NOTIF_SEQ.NEXTVAL,
            donor_rec.donor_id,
            NULL,
            'URGENT: ' || v_hospital_name || ' in ' || v_city ||
            ' has critically low ' || :NEW.blood_type || ' blood (' ||
            :NEW.units_available || ' units left). Please donate!',
            SYSDATE,
            0,
            'critical_alert'
        );
    END LOOP;
END;
/

-- ============================================================
-- Trigger created.
-- Next: Run procedure.sql to create the donor matching procedure.
-- ============================================================
