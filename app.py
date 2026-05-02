from flask import Flask, render_template, request, redirect, url_for, flash, session
import oracledb

app = Flask(__name__)
app.secret_key = "GO4DM_secret"

# =========================
# DATABASE CONNECTION
# =========================
conn = oracledb.connect(user="system", password="0408", dsn="localhost/XEPDB1")
cursor = conn.cursor()

# =========================
# LINKED LIST (Volunteers — in-memory)
# =========================
class Node:
    def __init__(self, name, location, skill=""):
        self.name = name
        self.location = location
        self.skill = skill
        self.next = None

class LinkedList:
    def __init__(self):
        self.head = None

    def add_node(self, name, location, skill=""):
        new_node = Node(name, location, skill)
        if not self.head:
            self.head = new_node
        else:
            current = self.head
            while current.next:
                current = current.next
            current.next = new_node

    def delete_node(self, index):
        if not self.head:
            return
        if index == 0:
            self.head = self.head.next
            return
        current = self.head
        prev = None
        i = 0
        while current and i < index:
            prev = current
            current = current.next
            i += 1
        if current:
            prev.next = current.next

    def get_all_nodes(self):
        nodes = []
        current = self.head
        while current:
            nodes.append(current)
            current = current.next
        return nodes

linkedlist_instance = LinkedList()

# =========================
# LANDING PAGE — Role Selection
# =========================
@app.route('/')
def landing():
    return render_template('landing.html')

# =========================
# CITIZEN PORTAL
# =========================
@app.route('/citizen', methods=['GET', 'POST'])
def citizen_portal():
    message = None
    if request.method == 'POST':
        action = request.form.get('action')

        # --- Register Citizen ---
        if action == 'register':
            try:
                cursor.execute(
                    "INSERT INTO Citizen (name, cnic, dob, location, phone) "
                    "VALUES (:1,:2,TO_DATE(:3,'YYYY-MM-DD'),:4,:5)",
                    (
                        request.form['name'],
                        request.form['cnic'],
                        request.form['dob'],
                        request.form['location'],
                        request.form.get('phone', '')
                    )
                )
                conn.commit()
                message = {'type': 'success', 'text': 'Citizen registered successfully!'}
            except Exception as e:
                conn.rollback()
                message = {'type': 'error', 'text': f'Registration failed: {str(e)}'}

        # --- Submit Rescue Request ---
        elif action == 'rescue_request':
            cnic = request.form.get('cnic', '').strip()
            try:
                cursor.execute("SELECT citizen_id FROM Citizen WHERE cnic=:1", (cnic,))
                row = cursor.fetchone()
                if not row:
                    message = {'type': 'error', 'text': 'CNIC not found. Please register first.'}
                else:
                    citizen_id = row[0]
                    cursor.execute(
                        "INSERT INTO Rescue_Request (citizen_id, location, disaster, description, status, priority) "
                        "VALUES (:1,:2,:3,:4,'pending',:5)",
                        (
                            citizen_id,
                            request.form['location'],
                            request.form['disaster'],
                            request.form.get('description', ''),
                            request.form['priority']
                        )
                    )
                    conn.commit()
                    message = {'type': 'success', 'text': 'Rescue request submitted! Help is on the way.'}
            except Exception as e:
                conn.rollback()
                message = {'type': 'error', 'text': f'Request failed: {str(e)}'}

        # --- Check Request Status ---
        elif action == 'check_status':
            cnic = request.form.get('lookup_cnic', '').strip()
            cursor.execute(
                "SELECT rr.request_id, rr.disaster, rr.location, rr.status, rr.priority, "
                "TO_CHAR(rr.created_at,'YYYY-MM-DD HH24:MI') "
                "FROM Rescue_Request rr JOIN Citizen c ON c.citizen_id=rr.citizen_id "
                "WHERE c.cnic=:1 ORDER BY rr.request_id DESC",
                (cnic,)
            )
            rows = cursor.fetchall()
            citizen_requests = [{'id':r[0],'disaster':r[1],'location':r[2],'status':r[3],'priority':r[4],'created':r[5]} for r in rows]
            return render_template('citizen_portal.html', message=message, citizen_requests=citizen_requests, lookup_cnic=cnic)

    return render_template('citizen_portal.html', message=message)

# =========================
# RESCUE TEAM PORTAL
# =========================
@app.route('/team_portal', methods=['GET', 'POST'])
def team_portal():
    message = None
    if request.method == 'POST':
        action = request.form.get('action')

        # --- Register as Volunteer ---
        if action == 'register_volunteer':
            try:
                cursor.execute(
                    "INSERT INTO Rescue_Team (team_name, location, team_type, status) VALUES (:1,:2,'Volunteer','active')",
                    (request.form['team_name'], request.form['location'])
                )
                conn.commit()
                cursor.execute("SELECT MAX(team_id) FROM Rescue_Team")
                new_id = cursor.fetchone()[0]
                cursor.execute(
                    "INSERT INTO Volunteer (team_id, skill, availability) VALUES (:1,:2,'available')",
                    (new_id, request.form.get('skill', ''))
                )
                conn.commit()
                linkedlist_instance.add_node(request.form['team_name'], request.form['location'], request.form.get('skill',''))
                message = {'type': 'success', 'text': f"Volunteer team '{request.form['team_name']}' registered successfully!"}
            except Exception as e:
                conn.rollback()
                message = {'type': 'error', 'text': f'Registration failed: {str(e)}'}

        # --- Register as NGO ---
        elif action == 'register_ngo':
            try:
                cursor.execute(
                    "INSERT INTO Rescue_Team (team_name, location, team_type, status) VALUES (:1,:2,'NGO','active')",
                    (request.form['team_name'], request.form['location'])
                )
                conn.commit()
                cursor.execute("SELECT MAX(team_id) FROM Rescue_Team")
                new_id = cursor.fetchone()[0]
                cursor.execute(
                    "INSERT INTO NGO (team_id, org_name, registration, focus_area) VALUES (:1,:2,:3,:4)",
                    (new_id, request.form.get('org_name',''), request.form.get('registration',''), request.form.get('focus_area',''))
                )
                conn.commit()
                message = {'type': 'success', 'text': f"NGO '{request.form['org_name']}' registered successfully!"}
            except Exception as e:
                conn.rollback()
                message = {'type': 'error', 'text': f'Registration failed: {str(e)}'}

        # --- Mark Task as Done ---
        elif action == 'mark_done':
            assignment_id = request.form.get('assignment_id')
            request_id = request.form.get('request_id')
            try:
                # Update rescue request status to completed
                cursor.execute(
                    "UPDATE Rescue_Request SET status='completed' WHERE request_id=:1",
                    (int(request_id),)
                )
                # Check if already in Completed_Rescue
                cursor.execute("SELECT COUNT(*) FROM Completed_Rescue WHERE request_id=:1", (int(request_id),))
                exists = cursor.fetchone()[0]
                if not exists:
                    cursor.execute(
                        "INSERT INTO Completed_Rescue (request_id, outcome) VALUES (:1,'Rescue completed by assigned team')",
                        (int(request_id),)
                    )
                conn.commit()
                message = {'type': 'success', 'text': 'Task marked as completed!'}
            except Exception as e:
                conn.rollback()
                message = {'type': 'error', 'text': f'Failed: {str(e)}'}

    # Fetch assigned tasks for teams (lookup by team_name)
    lookup_team = request.args.get('team_id', '')
    team_assignments = []
    if lookup_team:
        try:
            cursor.execute("""
                SELECT ta.assignment_id, rr.request_id, c.name as citizen, rr.disaster,
                       rr.location, rr.priority, rr.status, rr.description,
                       TO_CHAR(ta.assigned_at,'YYYY-MM-DD HH24:MI')
                FROM Team_Assignment ta
                JOIN Rescue_Request rr ON rr.request_id = ta.request_id
                JOIN Citizen c ON c.citizen_id = rr.citizen_id
                WHERE ta.team_id = :1
                ORDER BY ta.assignment_id
            """, (int(lookup_team),))
            team_assignments = [{'assignment_id':r[0],'request_id':r[1],'citizen':r[2],
                                  'disaster':r[3],'location':r[4],'priority':r[5],
                                  'status':r[6],'description':r[7],'assigned_at':r[8]}
                                 for r in cursor.fetchall()]
        except:
            pass

    cursor.execute("SELECT team_id, team_name, team_type FROM Rescue_Team WHERE status='active' ORDER BY team_id")
    all_teams = [{'id':r[0],'name':r[1],'type':r[2]} for r in cursor.fetchall()]

    return render_template('team_portal.html', message=message,
                           team_assignments=team_assignments,
                           all_teams=all_teams,
                           selected_team=lookup_team)

# =========================
# ADMIN DASHBOARD
# =========================
@app.route('/admin_dashboard')
def home():
    cursor.execute("SELECT COUNT(*) FROM Resources")
    resources_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM Rescue_Request WHERE status='pending'")
    pending_rescues = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM Completed_Rescue")
    completed_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM Citizen")
    citizen_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM Rescue_Team")
    team_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM Admin")
    admin_count = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM Rescue_Request WHERE status='in_progress'")
    inprogress_count = cursor.fetchone()[0]

    summary = {
        "resources": resources_count,
        "pending_rescues": pending_rescues,
        "completed_rescues": completed_count,
        "citizens": citizen_count,
        "teams": team_count,
        "admins": admin_count,
        "inprogress": inprogress_count,
    }
    return render_template('home.html', summary=summary)

# =========================
# CITIZEN (Array page) — Admin only
# =========================
@app.route('/array', methods=['GET', 'POST'])
def manage_array():
    if request.method == 'POST':
        action = request.form.get('action')
        row_id = request.form.get('id')

        if row_id is not None and row_id.strip() != "":
            try:
                row_id = int(row_id)
            except ValueError:
                return "Error: Invalid ID"
        else:
            row_id = None

        if action == 'add':
            cursor.execute(
                "INSERT INTO Citizen (name, cnic, dob, location, phone) "
                "VALUES (:1,:2,TO_DATE(:3,'YYYY-MM-DD'),:4,:5)",
                (request.form['name'], request.form['cnic'], request.form['dob'],
                 request.form['location'], request.form.get('phone', ''))
            )
            conn.commit()

        elif action == 'update' and row_id is not None:
            cursor.execute(
                "UPDATE Citizen SET name=:1, cnic=:2, dob=TO_DATE(:3,'YYYY-MM-DD'), "
                "location=:4, phone=:5 WHERE citizen_id=:6",
                (request.form['name'], request.form['cnic'], request.form['dob'],
                 request.form['location'], request.form.get('phone', ''), row_id)
            )
            conn.commit()

        elif action == 'delete' and row_id is not None:
            cursor.execute("DELETE FROM Completed_Rescue WHERE request_id IN "
                           "(SELECT request_id FROM Rescue_Request WHERE citizen_id=:1)", (row_id,))
            cursor.execute("DELETE FROM Rescue_Request WHERE citizen_id=:1", (row_id,))
            cursor.execute("DELETE FROM Citizen WHERE citizen_id=:1", (row_id,))
            conn.commit()

    cursor.execute("SELECT citizen_id, name, cnic, TO_CHAR(dob,'YYYY-MM-DD'), location, phone FROM Citizen ORDER BY citizen_id")
    users = [{'id':r[0],'name':r[1],'cnic':r[2],'dob':r[3],'location':r[4],'phone':r[5]} for r in cursor.fetchall()]
    return render_template('array.html', users=users)

# =========================
# RESOURCES (Stack page)
# =========================
@app.route('/stack', methods=['GET', 'POST'])
def stack_page():
    if request.method == 'POST':
        action = request.form.get("action")
        row_id = request.form.get("id")

        if action == "add":
            cursor.execute(
                "INSERT INTO Resources (name, location, resource_type, status, quantity) VALUES (:1,:2,:3,'available',:4)",
                (request.form['name'], request.form['location'],
                 request.form.get('resource_type', 'General'),
                 int(request.form.get('quantity', 1)))
            )
            conn.commit()
            res_type = request.form.get('resource_type', 'General')
            if res_type in ('Hospital', 'Shelter', 'Essentials'):
                cursor.execute("SELECT MAX(resource_id) FROM Resources")
                new_id = cursor.fetchone()[0]
                if res_type == 'Hospital':
                    cursor.execute("INSERT INTO Hospital (resource_id, bed_capacity, speciality) VALUES (:1,:2,:3)",
                                   (new_id, request.form.get('bed_capacity', 0), request.form.get('speciality', '')))
                elif res_type == 'Shelter':
                    cursor.execute("INSERT INTO Shelter (resource_id, capacity, shelter_type) VALUES (:1,:2,:3)",
                                   (new_id, request.form.get('capacity', 0), request.form.get('shelter_type', '')))
                elif res_type == 'Essentials':
                    cursor.execute("INSERT INTO Essentials (resource_id, item_type, unit) VALUES (:1,:2,:3)",
                                   (new_id, request.form.get('item_type', ''), request.form.get('unit', '')))
                conn.commit()

        elif action == "update" and row_id:
            cursor.execute(
                "UPDATE Resources SET name=:1, location=:2, status=:3, quantity=:4 WHERE resource_id=:5",
                (request.form.get("new_name"), request.form.get("new_location"),
                 request.form.get("new_status", "available"),
                 int(request.form.get("new_quantity", 1)), int(row_id))
            )
            conn.commit()
        elif action == "delete" and row_id:
            cursor.execute("DELETE FROM Resources WHERE resource_id=:1", (int(row_id),))
            conn.commit()

    cursor.execute("SELECT r.resource_id, r.name, r.location, r.resource_type, r.status, r.quantity FROM Resources r ORDER BY r.resource_id")
    stack = [{'id':r[0],'name':r[1],'location':r[2],'resource_type':r[3],'status':r[4],'quantity':r[5]} for r in cursor.fetchall()]
    return render_template("stack.html", stack=stack)

# =========================
# RESCUE QUEUE
# =========================
@app.route('/queue', methods=['GET', 'POST'])
def manage_queue():
    cursor.execute("SELECT citizen_id, name, cnic FROM Citizen ORDER BY citizen_id")
    citizens = [{'id':r[0],'name':r[1],'cnic':r[2]} for r in cursor.fetchall()]

    cursor.execute("SELECT admin_id, name FROM Admin ORDER BY admin_id")
    admins = [{'id':r[0],'name':r[1]} for r in cursor.fetchall()]

    if request.method == 'POST':
        action = request.form.get('action')

        if action == 'enqueue':
            citizen_id = request.form.get('citizen_id')
            if citizen_id is None or citizen_id.strip() == "":
                return "Error: Citizen ID is missing"
            try:
                citizen_id = int(citizen_id)
            except ValueError:
                return "Error: Citizen ID must be a number"
            admin_id = request.form.get('admin_id') or None
            cursor.execute(
                "INSERT INTO Rescue_Request (citizen_id, location, disaster, description, status, priority, admin_id) "
                "VALUES (:1,:2,:3,:4,'pending',:5,:6)",
                (citizen_id, request.form['location'], request.form['disaster'],
                 request.form.get('description',''), request.form['priority'],
                 int(admin_id) if admin_id else None)
            )
            conn.commit()

        elif action == 'dequeue':
            cursor.execute("SELECT request_id FROM RESCUE_REQUEST WHERE STATUS='pending' ORDER BY request_id FETCH FIRST 1 ROWS ONLY")
            row = cursor.fetchone()
            if row:
                cursor.execute("UPDATE Rescue_Request SET status='completed' WHERE request_id=:1", (row[0],))
                cursor.execute("INSERT INTO Completed_Rescue (request_id, outcome) VALUES (:1,'Rescue completed successfully')", (row[0],))
                conn.commit()

        elif action == 'update_status':
            request_id = request.form.get('request_id')
            new_status = request.form.get('new_status')
            if request_id:
                try:
                    request_id = int(request_id)
                except ValueError:
                    return "Error: Invalid Request ID"
                cursor.execute("UPDATE Rescue_Request SET status=:1 WHERE request_id=:2", (new_status, request_id))
                if new_status == 'completed':
                    cursor.execute("SELECT COUNT(*) FROM Completed_Rescue WHERE request_id=:1", (request_id,))
                    if cursor.fetchone()[0] == 0:
                        cursor.execute("INSERT INTO Completed_Rescue (request_id, outcome) VALUES (:1,:2)",
                                       (request_id, 'Rescue completed by assigned team'))
                conn.commit()

    cursor.execute("""
        SELECT rr.request_id, c.name, rr.location, rr.disaster, rr.status, rr.priority,
               rr.description, TO_CHAR(rr.created_at, 'YYYY-MM-DD HH24:MI')
        FROM Rescue_Request rr JOIN Citizen c ON c.citizen_id = rr.citizen_id
        WHERE rr.status = 'pending' ORDER BY rr.request_id
    """)
    queue = [{'id':r[0],'person':r[1],'location':r[2],'disaster':r[3],'status':r[4],
              'priority':r[5],'description':r[6],'created_at':r[7]} for r in cursor.fetchall()]

    cursor.execute("""
        SELECT c.name, rr.location, rr.disaster,
               TO_CHAR(cr.completion_time,'YYYY-MM-DD HH24:MI'), cr.outcome
        FROM Completed_Rescue cr JOIN Rescue_Request rr ON rr.request_id = cr.request_id
        JOIN Citizen c ON c.citizen_id = rr.citizen_id ORDER BY cr.rescue_id
    """)
    completed = [{'person':r[0],'location':r[1],'disaster':r[2],'completion_time':r[3],'outcome':r[4]} for r in cursor.fetchall()]

    return render_template('queue.html', queue=queue, completed=completed, citizens=citizens, admins=admins)

# =========================
# VOLUNTEERS — LINKED LIST
# =========================
@app.route('/linkedlist', methods=['GET', 'POST'])
def manage_linkedlist():
    if request.method == 'POST':
        name = request.form.get('name')
        location = request.form.get('location')
        skill = request.form.get('skill', '')
        if name and location:
            linkedlist_instance.add_node(name, location, skill)
            cursor.execute("INSERT INTO Rescue_Team (team_name, location, team_type, status) VALUES (:1,:2,'Volunteer','active')", (name, location))
            conn.commit()
            cursor.execute("SELECT MAX(team_id) FROM Rescue_Team")
            new_team_id = cursor.fetchone()[0]
            cursor.execute("INSERT INTO Volunteer (team_id, skill, availability) VALUES (:1,:2,'available')", (new_team_id, skill))
            conn.commit()

    nodes = linkedlist_instance.get_all_nodes()
    cursor.execute("""
        SELECT rt.team_id, rt.team_name, rt.location, v.skill, v.availability
        FROM Rescue_Team rt JOIN Volunteer v ON v.team_id = rt.team_id ORDER BY rt.team_id
    """)
    db_volunteers = [{'id':r[0],'name':r[1],'location':r[2],'skill':r[3],'availability':r[4]} for r in cursor.fetchall()]
    return render_template('linkedlist.html', nodes=nodes, db_volunteers=db_volunteers)

@app.route('/linkedlist/delete/<int:index>')
def delete_linkedlist_node(index):
    linkedlist_instance.delete_node(index)
    return redirect(url_for('manage_linkedlist'))

# =========================
# ADMIN PAGE
# =========================
@app.route('/admin', methods=['GET', 'POST'])
def manage_admin():
    if request.method == 'POST':
        action = request.form.get('action')
        row_id = request.form.get('id')
        if action == 'add':
            cursor.execute("INSERT INTO Admin (name, email, phone) VALUES (:1,:2,:3)",
                           (request.form['name'], request.form['email'], request.form.get('phone','')))
            conn.commit()
        elif action == 'delete' and row_id:
            cursor.execute("DELETE FROM Admin WHERE admin_id=:1", (int(row_id),))
            conn.commit()

    cursor.execute("SELECT admin_id, name, email, phone, TO_CHAR(created_at,'YYYY-MM-DD') FROM Admin ORDER BY admin_id")
    admins = [{'id':r[0],'name':r[1],'email':r[2],'phone':r[3],'created_at':r[4]} for r in cursor.fetchall()]
    return render_template('admin.html', admins=admins)

# =========================
# RESCUE TEAMS
# =========================
@app.route('/teams', methods=['GET', 'POST'])
def manage_teams():
    cursor.execute("SELECT admin_id, name FROM Admin ORDER BY admin_id")
    admins = [{'id':r[0],'name':r[1]} for r in cursor.fetchall()]

    if request.method == 'POST':
        action = request.form.get('action')
        row_id = request.form.get('id')
        team_type = request.form.get('team_type', 'NGO')
        admin_id = request.form.get('admin_id') or None

        if action == 'add':
            cursor.execute("INSERT INTO Rescue_Team (team_name, location, team_type, status, admin_id) VALUES (:1,:2,:3,'active',:4)",
                           (request.form['team_name'], request.form['location'], team_type, int(admin_id) if admin_id else None))
            conn.commit()
            cursor.execute("SELECT MAX(team_id) FROM Rescue_Team")
            new_id = cursor.fetchone()[0]
            if team_type == 'NGO':
                cursor.execute("INSERT INTO NGO (team_id, org_name, registration, focus_area) VALUES (:1,:2,:3,:4)",
                               (new_id, request.form.get('org_name',''), request.form.get('registration',''), request.form.get('focus_area','')))
            elif team_type == 'Volunteer':
                cursor.execute("INSERT INTO Volunteer (team_id, skill, availability) VALUES (:1,:2,'available')", (new_id, request.form.get('skill','')))
            conn.commit()

        elif action == 'delete' and row_id:
            cursor.execute("DELETE FROM Rescue_Team WHERE team_id=:1", (int(row_id),))
            conn.commit()

    cursor.execute("""
        SELECT rt.team_id, rt.team_name, rt.location, rt.team_type, rt.status, a.name as admin_name
        FROM Rescue_Team rt LEFT JOIN Admin a ON a.admin_id = rt.admin_id ORDER BY rt.team_id
    """)
    teams = [{'id':r[0],'name':r[1],'location':r[2],'type':r[3],'status':r[4],'admin':r[5]} for r in cursor.fetchall()]
    return render_template('teams.html', teams=teams, admins=admins)

# =========================
# TEAM ASSIGNMENTS
# =========================
@app.route('/assignments', methods=['GET', 'POST'])
def manage_assignments():
    cursor.execute("SELECT request_id, location, disaster FROM Rescue_Request WHERE status IN ('pending','in_progress') ORDER BY request_id")
    requests_list = [{'id':r[0],'location':r[1],'disaster':r[2]} for r in cursor.fetchall()]

    cursor.execute("SELECT team_id, team_name, team_type FROM Rescue_Team WHERE status='active' ORDER BY team_id")
    teams = [{'id':r[0],'name':r[1],'type':r[2]} for r in cursor.fetchall()]

    cursor.execute("SELECT admin_id, name FROM Admin ORDER BY admin_id")
    admins = [{'id':r[0],'name':r[1]} for r in cursor.fetchall()]

    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'assign':
            req_id = request.form.get('request_id')
            team_id = request.form.get('team_id')
            admin_id = request.form.get('admin_id') or None
            try:
                cursor.execute("INSERT INTO Team_Assignment (request_id, team_id, admin_id) VALUES (:1,:2,:3)",
                               (int(req_id), int(team_id), int(admin_id) if admin_id else None))
                cursor.execute("UPDATE Rescue_Request SET status='in_progress' WHERE request_id=:1 AND status='pending'", (int(req_id),))
                conn.commit()
            except Exception:
                conn.rollback()
        elif action == 'delete':
            assign_id = request.form.get('assignment_id')
            cursor.execute("DELETE FROM Team_Assignment WHERE assignment_id=:1", (int(assign_id),))
            conn.commit()

    cursor.execute("""
        SELECT ta.assignment_id, rr.request_id, c.name as citizen, rr.disaster,
               rt.team_name, rt.team_type,
               TO_CHAR(ta.assigned_at,'YYYY-MM-DD HH24:MI'), a.name as admin_name
        FROM Team_Assignment ta
        JOIN Rescue_Request rr ON rr.request_id = ta.request_id
        JOIN Citizen c ON c.citizen_id = rr.citizen_id
        JOIN Rescue_Team rt ON rt.team_id = ta.team_id
        LEFT JOIN Admin a ON a.admin_id = ta.admin_id
        ORDER BY ta.assignment_id
    """)
    assignments = [{'id':r[0],'request_id':r[1],'citizen':r[2],'disaster':r[3],
                    'team':r[4],'team_type':r[5],'assigned_at':r[6],'admin':r[7]} for r in cursor.fetchall()]

    return render_template('assignments.html', assignments=assignments,
                           requests=requests_list, teams=teams, admins=admins)

# =========================
# RESOURCE ALLOCATIONS
# =========================
@app.route('/allocations', methods=['GET', 'POST'])
def manage_allocations():
    cursor.execute("SELECT request_id, location, disaster FROM Rescue_Request WHERE status IN ('pending','in_progress') ORDER BY request_id")
    requests_list = [{'id':r[0],'location':r[1],'disaster':r[2]} for r in cursor.fetchall()]

    cursor.execute("SELECT resource_id, name, resource_type, quantity FROM Resources WHERE status='available' ORDER BY resource_id")
    resources = [{'id':r[0],'name':r[1],'type':r[2],'quantity':r[3]} for r in cursor.fetchall()]

    cursor.execute("SELECT admin_id, name FROM Admin ORDER BY admin_id")
    admins = [{'id':r[0],'name':r[1]} for r in cursor.fetchall()]

    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'allocate':
            req_id = request.form.get('request_id')
            res_id = request.form.get('resource_id')
            qty = request.form.get('quantity_used', 1)
            admin_id = request.form.get('admin_id') or None
            try:
                cursor.execute("INSERT INTO Resource_Allocation (request_id, resource_id, admin_id, quantity_used) VALUES (:1,:2,:3,:4)",
                               (int(req_id), int(res_id), int(admin_id) if admin_id else None, int(qty)))
                cursor.execute("UPDATE Resources SET status='allocated' WHERE resource_id=:1", (int(res_id),))
                conn.commit()
            except Exception:
                conn.rollback()
        elif action == 'delete':
            alloc_id = request.form.get('allocation_id')
            cursor.execute("UPDATE Resources SET status='available' WHERE resource_id=(SELECT resource_id FROM Resource_Allocation WHERE allocation_id=:1)", (int(alloc_id),))
            cursor.execute("DELETE FROM Resource_Allocation WHERE allocation_id=:1", (int(alloc_id),))
            conn.commit()

    cursor.execute("""
        SELECT ra.allocation_id, rr.request_id, c.name as citizen, rr.disaster,
               res.name as resource_name, res.resource_type,
               ra.quantity_used, TO_CHAR(ra.allocated_at,'YYYY-MM-DD HH24:MI'), a.name as admin_name
        FROM Resource_Allocation ra
        JOIN Rescue_Request rr ON rr.request_id = ra.request_id
        JOIN Citizen c ON c.citizen_id = rr.citizen_id
        JOIN Resources res ON res.resource_id = ra.resource_id
        LEFT JOIN Admin a ON a.admin_id = ra.admin_id
        ORDER BY ra.allocation_id
    """)
    allocations = [{'id':r[0],'request_id':r[1],'citizen':r[2],'disaster':r[3],
                    'resource':r[4],'resource_type':r[5],'qty':r[6],
                    'allocated_at':r[7],'admin':r[8]} for r in cursor.fetchall()]

    return render_template('allocations.html', allocations=allocations,
                           requests=requests_list, resources=resources, admins=admins)

# =========================
# DATABASE VIEWS
# =========================
@app.route('/views')
def show_views():
    cursor.execute("SELECT citizen_id, name, cnic, TO_CHAR(dob,'YYYY-MM-DD'), location, phone FROM Citizen ORDER BY citizen_id")
    v_citizen = [{'id':r[0],'name':r[1],'cnic':r[2],'dob':r[3],'location':r[4],'phone':r[5]} for r in cursor.fetchall()]

    cursor.execute("SELECT resource_id, name, location, resource_type, status, quantity FROM Resources ORDER BY resource_id")
    v_resources = [{'id':r[0],'name':r[1],'location':r[2],'type':r[3],'status':r[4],'qty':r[5]} for r in cursor.fetchall()]

    cursor.execute("SELECT request_id, citizen_name, location, disaster, status, priority, created_at FROM v_rescue_request ORDER BY request_id")
    v_requests = [{'id':r[0],'citizen':r[1],'location':r[2],'disaster':r[3],'status':r[4],'priority':r[5],'created_at':r[6]} for r in cursor.fetchall()]

    cursor.execute("SELECT rescue_id, citizen_name, disaster, location, outcome, completion_time FROM v_completed_rescue ORDER BY rescue_id")
    v_completed = [{'id':r[0],'citizen':r[1],'disaster':r[2],'location':r[3],'outcome':r[4],'time':r[5]} for r in cursor.fetchall()]

    cursor.execute("SELECT assignment_id, citizen, disaster, team_name, team_type, admin_name, assigned_at FROM v_team_assignment ORDER BY assignment_id")
    v_assignments = [{'id':r[0],'citizen':r[1],'disaster':r[2],'team':r[3],'type':r[4],'admin':r[5],'at':r[6]} for r in cursor.fetchall()]

    cursor.execute("SELECT allocation_id, citizen, disaster, resource_name, resource_type, quantity_used, admin_name, allocated_at FROM v_resource_allocation ORDER BY allocation_id")
    v_allocations = [{'id':r[0],'citizen':r[1],'disaster':r[2],'resource':r[3],'type':r[4],'qty':r[5],'admin':r[6],'at':r[7]} for r in cursor.fetchall()]

    return render_template('views.html',
        v_citizen=v_citizen, v_resources=v_resources,
        v_requests=v_requests, v_completed=v_completed,
        v_assignments=v_assignments, v_allocations=v_allocations)

# =========================
# RUN
# =========================
if __name__ == '__main__':
    app.run(debug=True)