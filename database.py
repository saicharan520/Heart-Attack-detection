import sqlite3
import os
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import traceback

# Database file path
DB_PATH = 'iot_security.db'

def get_db_connection():
    """Create a connection to the SQLite database"""
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn
    except Exception as e:
        print(f"Database connection error: {str(e)}")
        raise

def init_db():
    """Initialize the database with schema"""
    try:
        # Check if database already exists
        if not os.path.exists(DB_PATH):
            conn = get_db_connection()
            
            # Read schema from file
            with open('schema.sql', 'r') as f:
                schema = f.read()
            
            # Execute schema
            conn.executescript(schema)
            
            # Create default admin and user accounts
            create_user('admin', 'admin123', 'admin@example.com', 'admin')
            create_user('user', 'user123', 'user@example.com', 'user')
            
            # Create additional test users with different roles
            create_user('engineer', 'engineer123', 'engineer@example.com', 'engineer')
            create_user('manager', 'manager123', 'manager@example.com', 'manager')
            create_user('operator', 'operator123', 'operator@example.com', 'operator')
            create_user('guest', 'guest123', 'guest@example.com', 'guest')
            
            conn.close()
            print(f"Database initialized at {DB_PATH}")
        else:
            print(f"Database already exists at {DB_PATH}")
    except Exception as e:
        print(f"Database initialization error: {str(e)}\n{traceback.format_exc()}")
        raise

def get_user(username):
    """Get user by username"""
    try:
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        conn.close()
        
        if user:
            return dict(user)
        return None
    except Exception as e:
        print(f"Get user error: {str(e)}")
        return None

def verify_user(username, password):
    """Verify user credentials"""
    try:
        user = get_user(username)
        
        if user and check_password_hash(user['password_hash'], password):
            # Log successful login attempt
            log_activity(username, 'login_attempt', 'Successful login attempt')
            return True, user
        
        # Log failed login attempt
        if username:
            log_activity(username, 'login_attempt', 'Failed login attempt')
        
        return False, None
    except Exception as e:
        print(f"User verification error: {str(e)}")
        return False, None

def create_user(username, password, email, role):
    """Create a new user"""
    try:
        conn = get_db_connection()
        
        # Check if username already exists
        existing_user = conn.execute('SELECT 1 FROM users WHERE username = ?', (username,)).fetchone()
        if existing_user:
            conn.close()
            return False, "Username already exists"
        
        # Hash password
        password_hash = generate_password_hash(password)
        
        # Insert new user
        try:
            conn.execute(
                'INSERT INTO users (username, password_hash, email, role, created_at) VALUES (?, ?, ?, ?, ?)',
                (username, password_hash, email, role, datetime.now().isoformat())
            )
            conn.commit()
            
            # Log user creation
            log_activity('system', 'user_create', f"Created new user {username} with role {role}")
            
            conn.close()
            return True, "User created successfully"
        except Exception as e:
            conn.close()
            return False, str(e)
    except Exception as e:
        print(f"Create user error: {str(e)}")
        return False, str(e)

def update_last_login(username):
    """Update user's last login time"""
    try:
        conn = get_db_connection()
        conn.execute(
            'UPDATE users SET last_login = ? WHERE username = ?',
            (datetime.now().isoformat(), username)
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Update last login error: {str(e)}")

def log_activity(username, action, details):
    """Log user activity"""
    try:
        conn = get_db_connection()
        conn.execute(
            'INSERT INTO activity_logs (username, action, details, timestamp) VALUES (?, ?, ?, ?)',
            (username, action, details, datetime.now().isoformat())
        )
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"Log activity error: {str(e)}")

def assign_sensor_to_user(username, sensor_id):
    """Assign a sensor to a user"""
    try:
        conn = get_db_connection()
        
        # Check if assignment already exists
        existing = conn.execute(
            'SELECT 1 FROM user_sensors WHERE username = ? AND sensor_id = ?', 
            (username, sensor_id)
        ).fetchone()
        
        if not existing:
            conn.execute(
                'INSERT INTO user_sensors (username, sensor_id) VALUES (?, ?)',
                (username, sensor_id)
            )
            conn.commit()
            
            # Log sensor assignment
            log_activity('system', 'sensor_assign', f"Assigned sensor {sensor_id} to user {username}")
        
        conn.close()
    except Exception as e:
        print(f"Assign sensor error: {str(e)}")

def get_user_sensors(username):
    """Get all sensors assigned to a user"""
    try:
        conn = get_db_connection()
        sensors = conn.execute(
            'SELECT sensor_id FROM user_sensors WHERE username = ?',
            (username,)
        ).fetchall()
        conn.close()
        
        return [sensor['sensor_id'] for sensor in sensors]
    except Exception as e:
        print(f"Get user sensors error: {str(e)}")
        return []

def get_user_activities(username):
    """Get activity logs for a user"""
    try:
        conn = get_db_connection()
        activities = conn.execute(
            'SELECT * FROM activity_logs WHERE username = ? ORDER BY timestamp DESC LIMIT 50',
            (username,)
        ).fetchall()
        conn.close()
        
        return [dict(activity) for activity in activities]
    except Exception as e:
        print(f"Get user activities error: {str(e)}")
        return []

def get_all_activity_logs(limit=200):
    """Get all activity logs from the database"""
    try:
        conn = get_db_connection()
        logs = conn.execute(
            'SELECT * FROM activity_logs ORDER BY timestamp DESC LIMIT ?',
            (limit,)
        ).fetchall()
        conn.close()
        
        return [dict(log) for log in logs]
    except Exception as e:
        print(f"Get all activity logs error: {str(e)}")
        return []

def get_user_statistics():
    """Get statistics about users"""
    try:
        conn = get_db_connection()
        
        # Total users
        total_users = conn.execute('SELECT COUNT(*) as count FROM users').fetchone()['count']
        
        # Count by role
        role_counts = conn.execute(
            'SELECT role, COUNT(*) as count FROM users GROUP BY role'
        ).fetchall()
        
        # Most active users
        active_users = conn.execute(
            '''
            SELECT u.username, u.role, COUNT(a.id) as activity_count 
            FROM users u
            JOIN activity_logs a ON u.username = a.username
            GROUP BY u.username
            ORDER BY activity_count DESC
            LIMIT 5
            '''
        ).fetchall()
        
        # Last registered users
        recent_users = conn.execute(
            'SELECT username, role, created_at FROM users ORDER BY created_at DESC LIMIT 5'
        ).fetchall()
        
        conn.close()
        
        return {
            'total_users': total_users,
            'role_counts': [dict(rc) for rc in role_counts],
            'active_users': [dict(au) for au in active_users],
            'recent_users': [dict(ru) for ru in recent_users]
        }
    except Exception as e:
        print(f"Get user statistics error: {str(e)}")
        return {}

def get_sensor_statistics():
    """Get statistics about sensors"""
    try:
        conn = get_db_connection()
        
        # Total sensor assignments
        total_assignments = conn.execute('SELECT COUNT(*) as count FROM user_sensors').fetchone()['count']
        
        # Assignments per user
        user_assignments = conn.execute(
            '''
            SELECT username, COUNT(sensor_id) as sensor_count
            FROM user_sensors
            GROUP BY username
            ORDER BY sensor_count DESC
            '''
        ).fetchall()
        
        # Most assigned sensors
        popular_sensors = conn.execute(
            '''
            SELECT sensor_id, COUNT(username) as user_count
            FROM user_sensors
            GROUP BY sensor_id
            ORDER BY user_count DESC
            LIMIT 10
            '''
        ).fetchall()
        
        conn.close()
        
        return {
            'total_assignments': total_assignments,
            'user_assignments': [dict(ua) for ua in user_assignments],
            'popular_sensors': [dict(ps) for ps in popular_sensors]
        }
    except Exception as e:
        print(f"Get sensor statistics error: {str(e)}")
        return {}

# Add function to get security statistics
def get_security_statistics():
    """Get statistics related to security events"""
    try:
        conn = get_db_connection()
        
        # Security-related activities
        security_actions = ['login_attempt', 'simulate_attack', 'reset_node', 'reset_all']
        security_logs = conn.execute(
            '''
            SELECT action, COUNT(*) as count
            FROM activity_logs
            WHERE action IN (?, ?, ?, ?)
            GROUP BY action
            ''',
            security_actions
        ).fetchall()
        
        # Failed login attempts
        failed_logins = conn.execute(
            '''
            SELECT COUNT(*) as count
            FROM activity_logs
            WHERE action = 'login_attempt' AND details LIKE 'Failed%'
            '''
        ).fetchone()['count']
        
        # Attack simulations by target
        attack_targets = conn.execute(
            '''
            SELECT details, COUNT(*) as count
            FROM activity_logs
            WHERE action = 'simulate_attack'
            GROUP BY details
            '''
        ).fetchall()
        
        conn.close()
        
        return {
            'security_events': [dict(sl) for sl in security_logs],
            'failed_logins': failed_logins,
            'attack_targets': [dict(at) for at in attack_targets]
        }
    except Exception as e:
        print(f"Get security statistics error: {str(e)}")
        return {}

# Initialize database when module is imported
init_db()
