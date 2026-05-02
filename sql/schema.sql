-- =====================================================
-- GO4DM DATABASE SCHEMA
-- Full ERD with ISA relationships and constraints
-- =====================================================

-- Drop all existing objects safely
BEGIN
    FOR obj IN (
        SELECT object_type, object_name FROM user_objects
        WHERE object_name IN (
            'CITIZEN','ADMIN','RESCUE_TEAM','VOLUNTEER','NGO',
            'RESOURCES','HOSPITAL','SHELTER','ESSENTIALS',
            'RESCUE_REQUEST','COMPLETED_RESCUE',
            'TEAM_ASSIGNMENT','RESOURCE_ALLOCATION'
        )
    ) LOOP
        BEGIN
            IF obj.object_type = 'TABLE' THEN
                EXECUTE IMMEDIATE 'DROP TABLE ' || obj.object_name || ' CASCADE CONSTRAINTS';
            END IF;
        EXCEPTION WHEN OTHERS THEN NULL;
        END;
    END LOOP;
END;
/

-- =====================================================
-- CORE ENTITIES
-- =====================================================

-- CITIZEN
CREATE TABLE Citizen (
    citizen_id   NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name         VARCHAR2(100) NOT NULL,
    cnic         VARCHAR2(20)  UNIQUE NOT NULL,
    dob          DATE,
    location     VARCHAR2(100),
    phone        VARCHAR2(20),
    created_at   TIMESTAMP DEFAULT SYSTIMESTAMP
);

-- ADMIN
CREATE TABLE Admin (
    admin_id     NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name         VARCHAR2(100) NOT NULL,
    email        VARCHAR2(100) UNIQUE NOT NULL,
    phone        VARCHAR2(20),
    created_at   TIMESTAMP DEFAULT SYSTIMESTAMP
);

-- RESCUE_TEAM (parent/supertype for Volunteer & NGO)
CREATE TABLE Rescue_Team (
    team_id      NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    team_name    VARCHAR2(100) NOT NULL,
    location     VARCHAR2(100),
    team_type    VARCHAR2(20)  NOT NULL CHECK (team_type IN ('Volunteer','NGO')),
    status       VARCHAR2(20)  DEFAULT 'active' CHECK (status IN ('active','inactive')),
    admin_id     NUMBER,       -- managed by an Admin (1:M)
    created_at   TIMESTAMP DEFAULT SYSTIMESTAMP,
    CONSTRAINT fk_team_admin FOREIGN KEY (admin_id) REFERENCES Admin(admin_id)
);

-- VOLUNTEER (ISA subtype of Rescue_Team)
CREATE TABLE Volunteer (
    volunteer_id  NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    team_id       NUMBER NOT NULL UNIQUE,   -- 1:1 with parent
    skill         VARCHAR2(100),
    availability  VARCHAR2(20) DEFAULT 'available' CHECK (availability IN ('available','on_mission','unavailable')),
    CONSTRAINT fk_vol_team FOREIGN KEY (team_id) REFERENCES Rescue_Team(team_id) ON DELETE CASCADE
);

-- NGO (ISA subtype of Rescue_Team)
CREATE TABLE NGO (
    ngo_id        NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    team_id       NUMBER NOT NULL UNIQUE,   -- 1:1 with parent
    org_name      VARCHAR2(100),
    registration  VARCHAR2(50),
    focus_area    VARCHAR2(100),
    CONSTRAINT fk_ngo_team FOREIGN KEY (team_id) REFERENCES Rescue_Team(team_id) ON DELETE CASCADE
);

-- =====================================================
-- RESOURCES (supertype)
-- =====================================================
CREATE TABLE Resources (
    resource_id    NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name           VARCHAR2(100) NOT NULL,
    location       VARCHAR2(100),
    resource_type  VARCHAR2(20) NOT NULL CHECK (resource_type IN ('Hospital','Shelter','Essentials','General')),
    status         VARCHAR2(20) DEFAULT 'available' CHECK (status IN ('available','allocated','maintenance')),
    quantity       NUMBER DEFAULT 1,
    admin_id       NUMBER,
    created_at     TIMESTAMP DEFAULT SYSTIMESTAMP,
    CONSTRAINT fk_res_admin FOREIGN KEY (admin_id) REFERENCES Admin(admin_id)
);

-- HOSPITAL (ISA subtype of Resources)
CREATE TABLE Hospital (
    hospital_id   NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    resource_id   NUMBER NOT NULL UNIQUE,
    bed_capacity  NUMBER,
    speciality    VARCHAR2(100),
    CONSTRAINT fk_hosp_res FOREIGN KEY (resource_id) REFERENCES Resources(resource_id) ON DELETE CASCADE
);

-- SHELTER (ISA subtype of Resources)
CREATE TABLE Shelter (
    shelter_id    NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    resource_id   NUMBER NOT NULL UNIQUE,
    capacity      NUMBER,
    shelter_type  VARCHAR2(50),
    CONSTRAINT fk_shelt_res FOREIGN KEY (resource_id) REFERENCES Resources(resource_id) ON DELETE CASCADE
);

-- ESSENTIALS (ISA subtype of Resources)
CREATE TABLE Essentials (
    essential_id  NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    resource_id   NUMBER NOT NULL UNIQUE,
    item_type     VARCHAR2(50),
    unit          VARCHAR2(20),
    CONSTRAINT fk_ess_res FOREIGN KEY (resource_id) REFERENCES Resources(resource_id) ON DELETE CASCADE
);

-- =====================================================
-- RESCUE REQUEST (submitted by Citizen)
-- =====================================================
CREATE TABLE Rescue_Request (
    request_id    NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    citizen_id    NUMBER NOT NULL,           -- M:1 with Citizen
    location      VARCHAR2(100),
    disaster      VARCHAR2(100),
    description   VARCHAR2(500),
    status        VARCHAR2(20) DEFAULT 'pending' CHECK (status IN ('pending','in_progress','completed','cancelled')),
    priority      VARCHAR2(10) DEFAULT 'medium' CHECK (priority IN ('low','medium','high','critical')),
    admin_id      NUMBER,                    -- managed by Admin
    created_at    TIMESTAMP DEFAULT SYSTIMESTAMP,
    CONSTRAINT fk_req_citizen FOREIGN KEY (citizen_id) REFERENCES Citizen(citizen_id),
    CONSTRAINT fk_req_admin   FOREIGN KEY (admin_id)   REFERENCES Admin(admin_id)
);

-- =====================================================
-- COMPLETED RESCUE (1:1 with Rescue_Request)
-- =====================================================
CREATE TABLE Completed_Rescue (
    rescue_id        NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id       NUMBER NOT NULL UNIQUE,   -- 1:1 with Rescue_Request
    completion_time  TIMESTAMP DEFAULT SYSTIMESTAMP,
    outcome          VARCHAR2(200),
    CONSTRAINT fk_comp_req FOREIGN KEY (request_id) REFERENCES Rescue_Request(request_id)
);

-- =====================================================
-- TEAM ASSIGNMENT (M:N — RescueRequest ↔ RescueTeam)
-- =====================================================
CREATE TABLE Team_Assignment (
    assignment_id   NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id      NUMBER NOT NULL,
    team_id         NUMBER NOT NULL,
    admin_id        NUMBER,
    assigned_at     TIMESTAMP DEFAULT SYSTIMESTAMP,
    CONSTRAINT fk_ta_request FOREIGN KEY (request_id) REFERENCES Rescue_Request(request_id) ON DELETE CASCADE,
    CONSTRAINT fk_ta_team    FOREIGN KEY (team_id)    REFERENCES Rescue_Team(team_id) ON DELETE CASCADE,
    CONSTRAINT fk_ta_admin   FOREIGN KEY (admin_id)   REFERENCES Admin(admin_id),
    CONSTRAINT uq_ta UNIQUE (request_id, team_id)     -- prevent duplicate assignments
);

-- =====================================================
-- RESOURCE ALLOCATION (M:N — RescueRequest ↔ Resources)
-- =====================================================
CREATE TABLE Resource_Allocation (
    allocation_id   NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id      NUMBER NOT NULL,
    resource_id     NUMBER NOT NULL,
    admin_id        NUMBER,
    quantity_used   NUMBER DEFAULT 1,
    allocated_at    TIMESTAMP DEFAULT SYSTIMESTAMP,
    CONSTRAINT fk_ra_request  FOREIGN KEY (request_id)  REFERENCES Rescue_Request(request_id) ON DELETE CASCADE,
    CONSTRAINT fk_ra_resource FOREIGN KEY (resource_id) REFERENCES Resources(resource_id) ON DELETE CASCADE,
    CONSTRAINT fk_ra_admin    FOREIGN KEY (admin_id)    REFERENCES Admin(admin_id),
    CONSTRAINT uq_ra UNIQUE (request_id, resource_id)
);

-- =====================================================
-- VERIFY
-- =====================================================
SELECT table_name FROM user_tables
WHERE table_name IN (
    'CITIZEN','ADMIN','RESCUE_TEAM','VOLUNTEER','NGO',
    'RESOURCES','HOSPITAL','SHELTER','ESSENTIALS',
    'RESCUE_REQUEST','COMPLETED_RESCUE',
    'TEAM_ASSIGNMENT','RESOURCE_ALLOCATION'
)
ORDER BY table_name;