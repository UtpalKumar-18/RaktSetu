-- ============================================================
-- RaktSetu — Blood Bank & Emergency Donor Network
-- Oracle 21c Database Schema
-- ============================================================
-- Run this script FIRST in Oracle SQL Developer.
-- It creates all sequences, tables, indexes, and reference data.
--
-- Execution order:
--   1. schema.sql   (this file)
--   2. trigger.sql
--   3. procedure.sql
--   4. seed.sql
-- ============================================================

-- ============================================================
-- SECTION 1: CLEANUP — Safe drop of existing objects
-- ============================================================
-- Drop tables in reverse dependency order to respect FKs
BEGIN EXECUTE IMMEDIATE 'DROP TABLE NOTIFICATION CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE MATCH_TABLE CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE DONATION CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE REQUEST CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE BLOODINVENTORY CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE BLOODTYPE CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE HOSPITAL CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP TABLE DONOR CASCADE CONSTRAINTS'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -942 THEN RAISE; END IF; END;
/

-- Drop sequences (ORA-02289 = sequence does not exist)
BEGIN EXECUTE IMMEDIATE 'DROP SEQUENCE NOTIF_SEQ'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -2289 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP SEQUENCE MATCH_SEQ'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -2289 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP SEQUENCE DONATION_SEQ'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -2289 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP SEQUENCE REQUEST_SEQ'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -2289 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP SEQUENCE INVENTORY_SEQ'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -2289 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP SEQUENCE BLOODTYPE_SEQ'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -2289 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP SEQUENCE HOSPITAL_SEQ'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -2289 THEN RAISE; END IF; END;
/
BEGIN EXECUTE IMMEDIATE 'DROP SEQUENCE DONOR_SEQ'; EXCEPTION WHEN OTHERS THEN IF SQLCODE != -2289 THEN RAISE; END IF; END;
/


-- ============================================================
-- SECTION 2: SEQUENCES (Oracle auto-increment mechanism)
-- ============================================================
-- NOCACHE ensures predictable sequential IDs on fresh schemas
CREATE SEQUENCE DONOR_SEQ     START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE HOSPITAL_SEQ  START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE BLOODTYPE_SEQ START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE INVENTORY_SEQ START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE REQUEST_SEQ   START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE DONATION_SEQ  START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE MATCH_SEQ     START WITH 1 INCREMENT BY 1 NOCACHE;
CREATE SEQUENCE NOTIF_SEQ     START WITH 1 INCREMENT BY 1 NOCACHE;


-- ============================================================
-- SECTION 3: TABLES
-- ============================================================

-- TABLE 1: DONOR — Registered blood donors
CREATE TABLE DONOR (
    donor_id      NUMBER        PRIMARY KEY,
    name          VARCHAR2(100) NOT NULL,
    blood_type    VARCHAR2(5)   NOT NULL,
    phone         VARCHAR2(15)  UNIQUE NOT NULL,
    city          VARCHAR2(100) NOT NULL,
    email         VARCHAR2(100) UNIQUE NOT NULL,
    password_hash VARCHAR2(255) NOT NULL,
    last_donated  DATE,
    is_available  NUMBER(1)     DEFAULT 1,
    created_at    DATE          DEFAULT SYSDATE,
    CONSTRAINT chk_donor_blood_type CHECK (
        blood_type IN ('A+','A-','B+','B-','O+','O-','AB+','AB-')
    ),
    CONSTRAINT chk_donor_available CHECK (is_available IN (0, 1))
);

-- TABLE 2: HOSPITAL — Registered hospitals and blood banks
CREATE TABLE HOSPITAL (
    hospital_id   NUMBER        PRIMARY KEY,
    name          VARCHAR2(150) NOT NULL,
    city          VARCHAR2(100) NOT NULL,
    phone         VARCHAR2(15)  NOT NULL,
    email         VARCHAR2(100) UNIQUE NOT NULL,
    address       VARCHAR2(500) NOT NULL,
    password_hash VARCHAR2(255) NOT NULL,
    created_at    DATE          DEFAULT SYSDATE
);

-- TABLE 3: BLOODTYPE — Reference table for blood type compatibility
-- compatible_with stores comma-separated list of types this type CAN DONATE TO
CREATE TABLE BLOODTYPE (
    type_id         NUMBER       PRIMARY KEY,
    type_name       VARCHAR2(5)  UNIQUE NOT NULL,
    compatible_with VARCHAR2(100) NOT NULL,
    description     VARCHAR2(255)
);

-- TABLE 4: BLOODINVENTORY — Blood stock per hospital per type (weak entity)
CREATE TABLE BLOODINVENTORY (
    inventory_id    NUMBER      PRIMARY KEY,
    hospital_id     NUMBER      NOT NULL,
    blood_type      VARCHAR2(5) NOT NULL,
    units_available NUMBER      DEFAULT 0,
    critical_level  NUMBER      DEFAULT 5,
    last_updated    DATE        DEFAULT SYSDATE,
    expiry_date     DATE        DEFAULT SYSDATE + 35,
    CONSTRAINT fk_inv_hospital FOREIGN KEY (hospital_id)
        REFERENCES HOSPITAL(hospital_id),
    CONSTRAINT uq_inv UNIQUE (hospital_id, blood_type)
);

-- TABLE 5: REQUEST — Emergency blood requests raised by hospitals
CREATE TABLE REQUEST (
    request_id      NUMBER       PRIMARY KEY,
    hospital_id     NUMBER       NOT NULL,
    blood_type      VARCHAR2(5)  NOT NULL,
    units_needed    NUMBER       NOT NULL,
    units_fulfilled NUMBER       DEFAULT 0,
    urgency         VARCHAR2(10) DEFAULT 'Normal',
    status          VARCHAR2(25) DEFAULT 'Open',
    requested_on    DATE         DEFAULT SYSDATE,
    CONSTRAINT fk_req_hospital FOREIGN KEY (hospital_id)
        REFERENCES HOSPITAL(hospital_id),
    CONSTRAINT chk_req_urgency CHECK (
        urgency IN ('Critical','High','Normal')
    ),
    CONSTRAINT chk_req_status CHECK (
        status IN ('Open','Partially Fulfilled','Fulfilled','Closed')
    )
);

-- TABLE 6: DONATION — Records of blood donations made by donors
CREATE TABLE DONATION (
    donation_id   NUMBER       PRIMARY KEY,
    donor_id      NUMBER       NOT NULL,
    hospital_id   NUMBER       NOT NULL,
    request_id    NUMBER,
    donation_date DATE         DEFAULT SYSDATE,
    units         NUMBER       DEFAULT 1,
    status        VARCHAR2(20) DEFAULT 'Scheduled',
    CONSTRAINT fk_don_donor FOREIGN KEY (donor_id)
        REFERENCES DONOR(donor_id),
    CONSTRAINT fk_don_hospital FOREIGN KEY (hospital_id)
        REFERENCES HOSPITAL(hospital_id),
    CONSTRAINT fk_don_request FOREIGN KEY (request_id)
        REFERENCES REQUEST(request_id),
    CONSTRAINT chk_don_status CHECK (
        status IN ('Scheduled','Completed','Cancelled')
    )
);

-- TABLE 7: MATCH_TABLE — Links donors to requests they are matched with
-- Named MATCH_TABLE because MATCH is an Oracle reserved word
CREATE TABLE MATCH_TABLE (
    match_id       NUMBER       PRIMARY KEY,
    request_id     NUMBER       NOT NULL,
    donor_id       NUMBER       NOT NULL,
    match_date     DATE         DEFAULT SYSDATE,
    match_status   VARCHAR2(20) DEFAULT 'Notified',
    response_date  DATE,
    donor_response VARCHAR2(10),
    CONSTRAINT fk_match_request FOREIGN KEY (request_id)
        REFERENCES REQUEST(request_id),
    CONSTRAINT fk_match_donor FOREIGN KEY (donor_id)
        REFERENCES DONOR(donor_id),
    CONSTRAINT chk_match_status CHECK (
        match_status IN ('Notified','Accepted','Declined','Expired')
    ),
    CONSTRAINT chk_donor_response CHECK (
        donor_response IS NULL OR donor_response IN ('accept','decline')
    )
);

-- TABLE 8: NOTIFICATION — Alerts and messages sent to donors
CREATE TABLE NOTIFICATION (
    notif_id   NUMBER       PRIMARY KEY,
    donor_id   NUMBER       NOT NULL,
    request_id NUMBER,
    message    CLOB         NOT NULL,
    sent_at    DATE         DEFAULT SYSDATE,
    is_read    NUMBER(1)    DEFAULT 0,
    notif_type VARCHAR2(20) DEFAULT 'request',
    CONSTRAINT fk_notif_donor FOREIGN KEY (donor_id)
        REFERENCES DONOR(donor_id),
    CONSTRAINT fk_notif_request FOREIGN KEY (request_id)
        REFERENCES REQUEST(request_id),
    CONSTRAINT chk_notif_read CHECK (is_read IN (0, 1)),
    CONSTRAINT chk_notif_type CHECK (
        notif_type IN ('request','critical_alert','system','donation')
    )
);


-- ============================================================
-- SECTION 4: INDEXES — Performance optimization
-- ============================================================
-- Indexes on columns frequently used in WHERE, JOIN, ORDER BY

-- Donor lookups by city, blood type, and availability
CREATE INDEX idx_donor_city      ON DONOR(city);
CREATE INDEX idx_donor_blood     ON DONOR(blood_type);
CREATE INDEX idx_donor_available ON DONOR(is_available);

-- Request filtering by status, urgency, and hospital
CREATE INDEX idx_request_status   ON REQUEST(status);
CREATE INDEX idx_request_urgency  ON REQUEST(urgency);
CREATE INDEX idx_request_hospital ON REQUEST(hospital_id);

-- Notification queries: unread per donor, by request
CREATE INDEX idx_notif_donor   ON NOTIFICATION(donor_id, is_read);
CREATE INDEX idx_notif_request ON NOTIFICATION(request_id);

-- Donation history lookups
CREATE INDEX idx_donation_donor    ON DONATION(donor_id);
CREATE INDEX idx_donation_hospital ON DONATION(hospital_id);

-- Match lookups by request and donor
CREATE INDEX idx_match_request ON MATCH_TABLE(request_id);
CREATE INDEX idx_match_donor   ON MATCH_TABLE(donor_id);

-- Inventory lookups by hospital
CREATE INDEX idx_inv_hospital ON BLOODINVENTORY(hospital_id);


-- ============================================================
-- SECTION 5: REFERENCE DATA — Blood Type Compatibility
-- ============================================================
-- compatible_with = comma-separated list of blood types this
-- type CAN DONATE TO (donation direction, not receive direction)
--
-- Example: O- can donate to ALL types → universal donor
-- Example: AB+ can only donate to AB+ → universal receiver

INSERT INTO BLOODTYPE (type_id, type_name, compatible_with, description)
VALUES (BLOODTYPE_SEQ.NEXTVAL, 'A+',  'A+,AB+',
        'Can donate to A+ and AB+');

INSERT INTO BLOODTYPE (type_id, type_name, compatible_with, description)
VALUES (BLOODTYPE_SEQ.NEXTVAL, 'A-',  'A+,A-,AB+,AB-',
        'Can donate to A+, A-, AB+, AB-');

INSERT INTO BLOODTYPE (type_id, type_name, compatible_with, description)
VALUES (BLOODTYPE_SEQ.NEXTVAL, 'B+',  'B+,AB+',
        'Can donate to B+ and AB+');

INSERT INTO BLOODTYPE (type_id, type_name, compatible_with, description)
VALUES (BLOODTYPE_SEQ.NEXTVAL, 'B-',  'B+,B-,AB+,AB-',
        'Can donate to B+, B-, AB+, AB-');

INSERT INTO BLOODTYPE (type_id, type_name, compatible_with, description)
VALUES (BLOODTYPE_SEQ.NEXTVAL, 'O+',  'A+,B+,O+,AB+',
        'Can donate to A+, B+, O+, AB+');

INSERT INTO BLOODTYPE (type_id, type_name, compatible_with, description)
VALUES (BLOODTYPE_SEQ.NEXTVAL, 'O-',  'A+,A-,B+,B-,O+,O-,AB+,AB-',
        'Universal Donor - can donate to ALL types');

INSERT INTO BLOODTYPE (type_id, type_name, compatible_with, description)
VALUES (BLOODTYPE_SEQ.NEXTVAL, 'AB+', 'AB+',
        'Can donate to AB+ only (Universal Receiver)');

INSERT INTO BLOODTYPE (type_id, type_name, compatible_with, description)
VALUES (BLOODTYPE_SEQ.NEXTVAL, 'AB-', 'AB+,AB-',
        'Can donate to AB+ and AB-');

COMMIT;

-- ============================================================
-- Schema creation complete.
-- Next: Run trigger.sql to create the critical inventory alert.
-- ============================================================
