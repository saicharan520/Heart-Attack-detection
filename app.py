from flask import Flask, render_template, request, jsonify, session, redirect, url_for, flash
from flask_socketio import SocketIO
from werkzeug.security import generate_password_hash, check_password_hash
import json
import random
import hashlib
import time
import threading
import os
import traceback
from datetime import datetime
import database as db

app = Flask(__name__)
app.config['SECRET_KEY'] = os.urandom(24)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='threading')

# Initialize data structures
iot_nodes = []
sensors = []
users = []
attack_history = []
current_routes = {}
system_logs = []  # Global system logs for all activity

# Add logging function
def log_system_event(event_type, details, success=True):
    """Log system events with timestamps and details"""
    timestamp = datetime.now().isoformat()
    log_entry = {
        'timestamp': timestamp,
        'event_type': event_type,
        'details': details,
        'success': success
    }
    system_logs.append(log_entry)
    # Also log to console for debugging
    print(f"[{timestamp}] {event_type}: {details} ({'Success' if success else 'Failed'})")
    return log_entry

# Load initial data
def initialize_data():
    try:
        global iot_nodes, sensors, users
        
        # Create IoT nodes in a grid-like pattern with at least 23 nodes
        node_positions = []
        rows, cols = 5, 5  # 5x5 grid = 25 nodes
        for r in range(rows):
            for c in range(cols):
                node_positions.append({
                    'x': 250 + c * 120,
                    'y': 120 + r * 120
                })
        
        # Shuffle positions for more natural look
        random.shuffle(node_positions)
        
        # Generate node names & types with variety
        node_types = ["Gateway", "Router", "Hub", "Bridge", "Processor"]
        
        # Create IoT nodes (minimum 23)
        for i in range(25):
            node_type = node_types[i % len(node_types)]
            iot_nodes.append({
                'id': f'node_{i}',
                'name': f'{node_type} {i}',
                'status': 'healthy',
                'position': node_positions[i],
                'connections': [],
                'type': node_type.lower(),
                'firmware': f'v{random.randint(1,5)}.{random.randint(0,9)}'
            })
        
        # Create connections between nodes (mesh network)
        for node in iot_nodes:
            # Connect to 3-5 nearest nodes
            other_nodes = [n for n in iot_nodes if n['id'] != node['id']]
            # Sort by distance
            other_nodes.sort(key=lambda n: ((n['position']['x'] - node['position']['x'])**2 + 
                                        (n['position']['y'] - node['position']['y'])**2)**0.5)
            # Connect to nearest nodes
            num_connections = random.randint(3, 5)
            for i in range(min(num_connections, len(other_nodes))):
                if other_nodes[i]['id'] not in node['connections']:
                    node['connections'].append(other_nodes[i]['id'])
                    # Add bidirectional connection
                    if node['id'] not in other_nodes[i]['connections']:
                        other_nodes[i]['connections'].append(node['id'])
        
        # Create at least 10 sensors with different types
        sensor_types = ['temperature', 'humidity', 'pressure', 'gas', 'motion', 'light', 'sound', 'proximity', 'voltage', 'current']
        sensor_positions = []
        
        # Generate positions on the left side
        for i in range(15):
            sensor_positions.append({
                'x': 50 + (i % 3) * 60,
                'y': 100 + (i // 3) * 80
            })
        
        for i in range(15):
            sensor_type = sensor_types[i % len(sensor_types)]
            sensors.append({
                'id': f'sensor_{i}',
                'name': f'{sensor_type.capitalize()} Sensor {i}',
                'type': sensor_type,
                'connected_to': random.choice([n['id'] for n in iot_nodes]),
                'position': sensor_positions[i],
                'status': 'active',
                'last_reading': generate_sensor_reading(sensor_type),
                'last_updated': datetime.now().isoformat(),
                'model': f'Model-{chr(65 + (i % 26))}{random.randint(100, 999)}',
                'accuracy': f'{random.randint(90, 99)}.{random.randint(0,9)}%'
            })
        
        # Create at least 10 users with different roles and access levels
        user_positions = []
        user_types = ['admin', 'engineer', 'operator', 'manager', 'guest']
        
        # Generate positions on the right side
        for i in range(15):
            user_positions.append({
                'x': 800 + (i % 3) * 70,
                'y': 100 + (i // 3) * 80
            })
        
        for i in range(15):
            user_type = user_types[i % len(user_types)]
            # Different numbers of sensors for different user types
            if user_type == 'admin':
                num_sensors = random.randint(8, 15)
            elif user_type in ['engineer', 'manager']:
                num_sensors = random.randint(5, 8)
            else:
                num_sensors = random.randint(1, 5)
                
            users.append({
                'id': f'user_{i}',
                'name': f'{user_type.capitalize()} User {i}',
                'email': f'user{i}@example.com',
                'role': user_type,
                'connected_to': random.choice([n['id'] for n in iot_nodes]),
                'position': user_positions[i],
                'sensors': random.sample([s['id'] for s in sensors], min(num_sensors, len(sensors))),
                'last_active': datetime.now().isoformat(),
                'access_level': 5 if user_type == 'admin' else (
                    4 if user_type == 'engineer' else (
                    3 if user_type == 'manager' else (
                    2 if user_type == 'operator' else 1
                ))),
                'department': random.choice(['IT', 'Operations', 'Security', 'Maintenance', 'Management'])
            })
        
        # Assign sensors to database users
        admin_user = db.get_user('admin')
        if admin_user:
            for sensor_id in random.sample([s['id'] for s in sensors], min(10, len(sensors))):
                db.assign_sensor_to_user('admin', sensor_id)
        
        regular_user = db.get_user('user')
        if regular_user:
            for sensor_id in random.sample([s['id'] for s in sensors], min(5, len(sensors))):
                db.assign_sensor_to_user('user', sensor_id)
                
        # Log successful initialization
        log_system_event('system_init', f"System initialized with {len(iot_nodes)} nodes, {len(sensors)} sensors, and {len(users)} users")
        
    except Exception as e:
        error_msg = f"Error initializing data: {str(e)}\n{traceback.format_exc()}"
        log_system_event('system_init', error_msg, success=False)

def generate_sensor_reading(sensor_type):
    """Generate a random sensor reading based on sensor type"""
    try:
        if sensor_type == 'temperature':
            return round(random.uniform(15, 35), 1)
        elif sensor_type == 'humidity':
            return round(random.uniform(30, 70), 1)
        elif sensor_type == 'pressure':
            return round(random.uniform(980, 1030), 1)
        elif sensor_type == 'gas':
            return round(random.uniform(0, 500), 1)
        elif sensor_type == 'motion':
            return random.randint(0, 5)
        elif sensor_type == 'light':
            return round(random.uniform(0, 1000), 1)
        elif sensor_type == 'sound':
            return round(random.uniform(30, 90), 1)
        elif sensor_type == 'proximity':
            return round(random.uniform(0, 100), 1)
        elif sensor_type == 'voltage':
            return round(random.uniform(0, 240), 1)
        elif sensor_type == 'current':
            return round(random.uniform(0, 20), 2)
        else:
            return 0
    except Exception as e:
        log_system_event('sensor_reading', f"Error generating sensor reading: {str(e)}", success=False)
        return 0

initialize_data()

# Security functions
def generate_hash(data, prev_hash=None):
    """Generate a hash for the data, including the previous hash if provided"""
    try:
        to_hash = str(data)
        if prev_hash:
            to_hash += prev_hash
        return hashlib.sha256(to_hash.encode()).hexdigest()
    except Exception as e:
        log_system_event('security', f"Hash generation failed: {str(e)}", success=False)
        # Return a fallback hash to prevent system failure
        return hashlib.sha256(str(random.random()).encode()).hexdigest()

def add_watermark(data):
    """Add a digital watermark to the data"""
    try:
        timestamp = int(time.time())
        return f"{data}|{timestamp}"
    except Exception as e:
        log_system_event('security', f"Watermark generation failed: {str(e)}", success=False)
        # Return original data with fallback timestamp
        return f"{data}|{int(time.time())}"

def verify_watermark(data):
    """Verify the digital watermark in the data"""
    try:
        parts = data.split('|')
        if len(parts) != 2:
            return False
        timestamp = int(parts[1])
        current_time = int(time.time())
        # Check if timestamp is within reasonable range (1 hour)
        return current_time - timestamp < 3600
    except Exception as e:
        log_system_event('security', f"Watermark verification failed: {str(e)}", success=False)
        return False

def detect_anomaly(data, sensor_type):
    """Simple anomaly detection based on sensor type"""
    try:
        value = float(data.split('|')[0])
        if sensor_type == 'temperature' and (value < -50 or value > 100):
            return True
        elif sensor_type == 'humidity' and (value < 0 or value > 100):
            return True
        elif sensor_type == 'pressure' and (value < 800 or value > 1200):
            return True
        elif sensor_type == 'gas' and (value< 0 or value > 1000):
            return True
        elif sensor_type == 'motion' and (value < 0 or value > 10):
            return True
        elif sensor_type == 'light' and (value < 0 or value > 2000):
            return True
        elif sensor_type == 'sound' and (value < 0 or value > 120):
            return True
        elif sensor_type == 'proximity' and (value < 0 or value > 200):
            return True
        elif sensor_type == 'voltage' and (value < 0 or value > 300):
            return True
        elif sensor_type == 'current' and (value < 0 or value > 30):
            return True
        return False
    except Exception as e:
        log_system_event('security', f"Anomaly detection failed: {str(e)}", success=False)
        return True  # If we can't parse the data, consider it anomalous

def find_route(start_node, end_node, avoid_nodes=None):
    """Find a route from start_node to end_node, avoiding specified nodes"""
    try:
        if avoid_nodes is None:
            avoid_nodes = []
        
        # Simple BFS for path finding
        queue = [(start_node, [start_node])]
        visited = set([start_node])
        
        while queue:
            (node, path) = queue.pop(0)
            
            if node == end_node:
                return path
            
            # Get all connections for the current node
            current_node = next((n for n in iot_nodes if n['id'] == node), None)
            if not current_node:
                continue
                
            for connection in current_node['connections']:
                if connection not in visited and connection not in avoid_nodes:
                    visited.add(connection)
                    queue.append((connection, path + [connection]))
        
        return None  # No path found
    except Exception as e:
        log_system_event('routing', f"Route finding failed: {str(e)}", success=False)
        return None

# Authentication routes
@app.route('/login', methods=['GET', 'POST'])
def login():
    try:
        if request.method == 'POST':
            username = request.form.get('username')
            password = request.form.get('password')
            
            success, user = db.verify_user(username, password)
            
            if success:
                session['username'] = username
                session['role'] = user['role']
                
                # Update last login time
                db.update_last_login(username)
                
                # Log activity
                db.log_activity(username, 'login', 'User logged in')
                log_system_event('auth', f"User {username} logged in successfully")
                
                if user['role'] == 'admin':
                    return redirect(url_for('admin'))
                else:
                    return redirect(url_for('user'))
            else:
                log_system_event('auth', f"Failed login attempt for user {username}", success=False)
                flash('Invalid username or password', 'danger')
        
        return render_template('login.html')
    except Exception as e:
        log_system_event('auth', f"Login error: {str(e)}", success=False)
        flash('An error occurred during login. Please try again.', 'danger')
        return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    try:
        if request.method == 'POST':
            username = request.form.get('username')
            password = request.form.get('password')
            email = request.form.get('email')
            
            success, message = db.create_user(username, password, email, 'user')
            
            if success:
                # Assign some random sensors to the new user
                for sensor_id in random.sample([s['id'] for s in sensors], min(3, len(sensors))):
                    db.assign_sensor_to_user(username, sensor_id)
                
                log_system_event('auth', f"New user registered: {username}")
                flash('Registration successful! You can now log in.', 'success')
                return redirect(url_for('login'))
            else:
                log_system_event('auth', f"Registration failed for {username}: {message}", success=False)
                flash(message, 'danger')
        
        return render_template('register.html')
    except Exception as e:
        log_system_event('auth', f"Registration error: {str(e)}", success=False)
        flash('An error occurred during registration. Please try again.', 'danger')
        return render_template('register.html')

@app.route('/logout')
def logout():
    try:
        if 'username' in session:
            username = session['username']
            db.log_activity(username, 'logout', 'User logged out')
            log_system_event('auth', f"User {username} logged out")
        
        session.pop('username', None)
        session.pop('role', None)
        return redirect(url_for('login'))
    except Exception as e:
        log_system_event('auth', f"Logout error: {str(e)}", success=False)
        return redirect(url_for('login'))

# Main routes
@app.route('/')
def index():
    try:
        if 'username' in session:
            if session['role'] == 'admin':
                return redirect(url_for('admin'))
            else:
                return redirect(url_for('user'))
        return redirect(url_for('login'))
    except Exception as e:
        log_system_event('routing', f"Index route error: {str(e)}", success=False)
        return redirect(url_for('login'))

@app.route('/admin')
def admin():
    try:
        if 'username' not in session or session['role'] != 'admin':
            return redirect(url_for('login'))
        return render_template('admin.html')
    except Exception as e:
        log_system_event('routing', f"Admin route error: {str(e)}", success=False)
        return redirect(url_for('login'))

@app.route('/user')
def user():
    try:
        if 'username' not in session:
            return redirect(url_for('login'))
        return render_template('user.html')
    except Exception as e:
        log_system_event('routing', f"User route error: {str(e)}", success=False)
        return redirect(url_for('login'))

@app.route('/attack')
def attack():
    try:
        if 'username' not in session or session['role'] != 'admin':
            return redirect(url_for('login'))
        return render_template('attack.html')
    except Exception as e:
        log_system_event('routing', f"Attack route error: {str(e)}", success=False)
        return redirect(url_for('login'))

@app.route('/logs')
def logs_view():
    try:
        if 'username' not in session or session['role'] != 'admin':
            return redirect(url_for('login'))
        
        # Get database logs
        db_logs = db.get_all_activity_logs()
        
        # Combine with system logs
        all_logs = []
        
        # Add system logs
        for log in system_logs:
            all_logs.append({
                'timestamp': log['timestamp'],
                'source': 'system',
                'event_type': log['event_type'],
                'details': log['details'],
                'success': log['success']
            })
        
        # Add database logs
        for log in db_logs:
            all_logs.append({
                'timestamp': log['timestamp'],
                'source': 'database',
                'event_type': log['action'],
                'details': log['details'],
                'username': log['username'],
                'success': True
            })
        
        # Sort by timestamp (newest first)
        all_logs.sort(key=lambda x: x['timestamp'], reverse=True)
        
        return render_template('logs.html', logs=all_logs)
    except Exception as e:
        log_system_event('routing', f"Logs route error: {str(e)}", success=False)
        return redirect(url_for('admin'))

# API endpoints
@app.route('/api/network_data')
def get_network_data():
    try:
        return jsonify({
            'nodes': iot_nodes,
            'sensors': sensors,
            'users': users,
            'attack_history': attack_history
        })
    except Exception as e:
        log_system_event('api', f"Network data API error: {str(e)}", success=False)
        return jsonify({'error': 'Failed to fetch network data'}), 500

@app.route('/api/system_logs')
def get_system_logs():
    try:
        if 'username' not in session or session['role'] != 'admin':
            return jsonify({'error': 'Unauthorized'}), 403
        return jsonify({'logs': system_logs})
    except Exception as e:
        log_system_event('api', f"System logs API error: {str(e)}", success=False)
        return jsonify({'error': 'Failed to fetch system logs'}), 500

@app.route('/api/sensor_details/<sensor_id>')
def get_sensor_details(sensor_id):
    try:
        sensor = next((s for s in sensors if s['id'] == sensor_id), None)
        if not sensor:
            return jsonify({'error': 'Sensor not found'}), 404
        
        # Get additional sensor details
        connected_node = next((n for n in iot_nodes if n['id'] == sensor['connected_to']), None)
        
        # Get users connected to this sensor
        connected_users = []
        for user in users:
            if sensor_id in user['sensors']:
                connected_users.append({
                    'id': user['id'],
                    'name': user['name'],
                    'role': user.get('role', 'user'),
                    'department': user.get('department', 'N/A')
                })
        
        # Generate realistic history data
        history = []
        base_value = float(sensor['last_reading'])
        for i in range(24):
            # Add some random variation but keep trend
            variation = random.uniform(-0.5, 0.5) * base_value * 0.1
            time_factor = abs(12 - i) / 12  # Generate a day cycle pattern
            cycle_variation = time_factor * base_value * 0.15
            
            value = base_value + variation + cycle_variation
            timestamp = (datetime.now().timestamp() - i * 3600) * 1000
            
            history.append({
                'timestamp': timestamp,
                'value': round(value, 2)
            })
            
        # Sort by timestamp (oldest first)
        history.sort(key=lambda x: x['timestamp'])
        
        return jsonify({
            'sensor': sensor,
            'connected_node': connected_node,
            'connected_users': connected_users,
            'history': history
        })
    except Exception as e:
        log_system_event('api', f"Sensor details API error for {sensor_id}: {str(e)}", success=False)
        return jsonify({'error': 'Failed to fetch sensor details'}), 500

@app.route('/api/user_details/<user_id>')
def get_user_details(user_id):
    try:
        user = next((u for u in users if u['id'] == user_id), None)
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        # Get additional user details
        connected_node = next((n for n in iot_nodes if n['id'] == user['connected_to']), None)
        
        # Get sensors connected to this user
        connected_sensors = []
        for sensor_id in user['sensors']:
            sensor = next((s for s in sensors if s['id'] == sensor_id), None)
            if sensor:
                connected_sensors.append(sensor)
        
        # Generate activity history with more details
        activity = []
        activity_types = ['data_fetch', 'login', 'settings_change', 'sensor_config', 'system_check']
        activity_details = {
            'data_fetch': ['Fetched temperature data', 'Downloaded sensor logs', 'Retrieved humidity readings'],
            'login': ['Logged in from office network', 'Logged in from remote location', 'First login of the day'],
            'settings_change': ['Updated profile settings', 'Changed notification preferences', 'Modified dashboard layout'],
            'sensor_config': ['Calibrated sensor', 'Changed sampling rate', 'Updated threshold values'],
            'system_check': ['Performed security audit', 'Ran diagnostics', 'Verified sensor connections']
        }
        
        for i in range(10):
            action_type = random.choice(activity_types)
            action_detail = random.choice(activity_details[action_type])
            
            activity.append({
                'timestamp': (datetime.now().timestamp() - i * random.randint(1, 5) * 3600) * 1000,
                'action': action_type,
                'details': action_detail,
                'source_ip': f"192.168.1.{random.randint(2, 254)}"
            })
        
        # Sort by timestamp (newest first)
        activity.sort(key=lambda x: x['timestamp'], reverse=True)
        
        return jsonify({
            'user': user,
            'connected_node': connected_node,
            'connected_sensors': connected_sensors,
            'activity': activity
        })
    except Exception as e:
        log_system_event('api', f"User details API error for {user_id}: {str(e)}", success=False)
        return jsonify({'error': 'Failed to fetch user details'}), 500

@app.route('/api/fetch_sensor_data', methods=['POST'])
def fetch_sensor_data():
    try:
        data = request.json
        user_id = data.get('user_id')
        sensor_id = data.get('sensor_id')
        
        # Find user and sensor
        user = next((u for u in users if u['id'] == user_id), None)
        sensor = next((s for s in sensors if s['id'] == sensor_id), None)
        
        if not user or not sensor:
            return jsonify({'error': 'User or sensor not found'}), 404
        
        # Find route from user to sensor
        start_node = user['connected_to']
        end_node = sensor['connected_to']
        
        # Find nodes to avoid (compromised nodes)
        compromised_nodes = [n['id'] for n in iot_nodes if n['status'] == 'compromised']
        
        route = find_route(start_node, end_node, compromised_nodes)
        if not route:
            log_system_event('routing', f"No route available from {user_id} to {sensor_id}", success=False)
            return jsonify({'error': 'No route available'}), 400
        
        # Generate sensor data
        sensor_type = sensor['type']
        value = generate_sensor_reading(sensor_type)
        
        # Apply security measures
        raw_data = str(value)
        watermarked_data = add_watermark(raw_data)
        data_hash = generate_hash(watermarked_data)
        
        # Store the route
        route_id = f"{user_id}_{sensor_id}_{int(time.time())}"
        current_routes[route_id] = {
            'route': route,
            'user_id': user_id,
            'sensor_id': sensor_id,
            'data': watermarked_data,
            'hash': data_hash,
            'status': 'active',
            'created_at': datetime.now().isoformat(),
            'security_checks': {
                'watermark': True,
                'hash': True,
                'anomaly': not detect_anomaly(raw_data, sensor_type)
            }
        }
        
        # Update sensor last reading
        sensor['last_reading'] = value
        sensor['last_updated'] = datetime.now().isoformat()
        
        # Update user last active
        user['last_active'] = datetime.now().isoformat()
        
        # Log activity if this is a real user
        if 'username' in session:
            db.log_activity(
                session['username'], 
                'fetch_data', 
                f"Fetched data from sensor {sensor_id}"
            )
        
        log_system_event('data_fetch', f"User {user_id} fetched data from sensor {sensor_id}, route: {route}")
        
        # Emit event to all clients
        socketio.emit('new_route', {
            'route_id': route_id,
            'route': route,
            'user_id': user_id,
            'sensor_id': sensor_id
        })
        
        # Simulate data transmission delay
        def send_data():
            try:
                time.sleep(2)  # Simulate network delay
                socketio.emit('data_received', {
                    'route_id': route_id,
                    'data': watermarked_data,
                    'hash': data_hash,
                    'sensor_type': sensor_type,
                    'sensor_id': sensor_id,
                    'user_id': user_id,
                    'value': value,
                    'security_checks': current_routes[route_id]['security_checks']
                })
                log_system_event('data_delivery', f"Data delivered to {user_id} from {sensor_id}")
            except Exception as e:
                log_system_event('data_delivery', f"Data delivery failed: {str(e)}", success=False)
        
        threading.Thread(target=send_data).start()
        
        return jsonify({
            'route_id': route_id,
            'route': route,
            'status': 'processing'
        })
    except Exception as e:
        error_details = traceback.format_exc()
        log_system_event('data_fetch', f"Error fetching sensor data: {str(e)}\n{error_details}", success=False)
        return jsonify({'error': 'An error occurred processing your request'}), 500

@app.route('/api/simulate_attack', methods=['POST'])
def simulate_attack():
    try:
        data = request.json
        node_id = data.get('node_id')
        attack_type = data.get('attack_type', 'data_tampering')
        
        # Find the node
        node = next((n for n in iot_nodes if n['id'] == node_id), None)
        if not node:
            return jsonify({'error': 'Node not found'}), 404
        
        # Mark node as compromised
        node['status'] = 'compromised'
        
        # Record attack with more details
        attack_record = {
            'id': len(attack_history) + 1,
            'timestamp': datetime.now().isoformat(),
            'node_id': node_id,
            'attack_type': attack_type,
            'status': 'active',
            'severity': random.choice(['critical', 'high', 'medium']),
            'source_ip': f"192.168.1.{random.randint(2, 254)}",
            'details': generate_attack_details(attack_type)
        }
        attack_history.append(attack_record)
        
        # Log activity if this is a real user
        if 'username' in session:
            db.log_activity(
                session['username'], 
                'simulate_attack', 
                f"Simulated {attack_type} attack on node {node_id}"
            )
        
        log_system_event('attack', f"{attack_type} attack on node {node_id} initiated")
        
        # Find affected routes
        affected_routes = []
        for route_id, route_data in current_routes.items():
            if node_id in route_data['route'] and route_data['status'] == 'active':
                affected_routes.append(route_id)
                
                # Try to find alternative route
                user_id = route_data['user_id']
                sensor_id = route_data['sensor_id']
                
                user = next((u for u in users if u['id'] == user_id), None)
                sensor = next((s for s in sensors if s['id'] == sensor_id), None)
                
                if user and sensor:
                    start_node = user['connected_to']
                    end_node = sensor['connected_to']
                    compromised_nodes = [n['id'] for n in iot_nodes if n['status'] == 'compromised']
                    
                    new_route = find_route(start_node, end_node, compromised_nodes)
                    if new_route:
                        # Update route
                        current_routes[route_id]['route'] = new_route
                        current_routes[route_id]['rerouted'] = True
                        current_routes[route_id]['rerouted_at'] = datetime.now().isoformat()
                        
                        # Log rerouting event
                        log_system_event('routing', f"Rerouted {route_id} due to compromised node {node_id}")
                        
                        # Emit reroute event
                        socketio.emit('reroute', {
                            'route_id': route_id,
                            'new_route': new_route,
                            'reason': f"Node {node_id} compromised by {attack_type}"
                        })
                    else:
                        # No alternative route available
                        current_routes[route_id]['status'] = 'failed'
                        current_routes[route_id]['failed_at'] = datetime.now().isoformat()
                        current_routes[route_id]['failure_reason'] = f"No alternative route after node {node_id} compromise"
                        
                        log_system_event('routing', f"Route {route_id} failed, no alternative available", success=False)
                        
                        socketio.emit('route_failed', {
                            'route_id': route_id,
                            'reason': f"No alternative route available after node {node_id} was compromised"
                        })
        
        # Emit attack event
        socketio.emit('attack_detected', {
            'attack_id': attack_record['id'],
            'node_id': node_id,
            'attack_type': attack_type,
            'affected_routes': affected_routes,
            'severity': attack_record['severity'],
            'details': attack_record['details']
        })
        
        return jsonify({
            'status': 'success',
            'attack_id': attack_record['id'],
            'affected_routes': affected_routes,
            'severity': attack_record['severity']
        })
    except Exception as e:
        error_details = traceback.format_exc()
        log_system_event('attack', f"Attack simulation failed: {str(e)}\n{error_details}", success=False)
        return jsonify({'error': 'An error occurred during attack simulation'}), 500

def generate_attack_details(attack_type):
    """Generate detailed information for different attack types"""
    if attack_type == "data_tampering":
        return {
            "method": random.choice(["packet injection", "man-in-the-middle", "replay attack"]),
            "modified_fields": random.sample(["timestamp", "value", "checksum", "destination"], random.randint(1, 3)),
            "detection_method": "hash verification failure"
        }
    elif attack_type == "hash_breaking":
        return {
            "method": random.choice(["collision attack", "length extension", "rainbow table"]),
            "target_algorithm": random.choice(["SHA-256", "MD5", "SHA-1"]),
            "detection_method": "hash chain verification"
        }
    elif attack_type == "watermark_removal":
        return {
            "method": random.choice(["signature stripping", "data filtering", "timestamp manipulation"]),
            "affected_components": random.sample(["timestamp", "source identifier", "integrity marker"], random.randint(1, 2)),
            "detection_method": "watermark verification failure"
        }
    elif attack_type == "anomaly_injection":
        return {
            "method": random.choice(["outlier insertion", "trend manipulation", "statistical deviation"]),
            "target_readings": random.choice(["temperature", "humidity", "pressure", "multiple"]),
            "detection_method": "statistical anomaly detection"
        }
    else:
        return {
            "method": "unknown",
            "detection_method": "security monitoring"
        }

@app.route('/api/reset_node', methods=['POST'])
def reset_node():
    try:
        data = request.json
        node_id = data.get('node_id')
        
        # Find the node
        node = next((n for n in iot_nodes if n['id'] == node_id), None)
        if not node:
            return jsonify({'error': 'Node not found'}), 404
        
        # Reset node status
        node['status'] = 'healthy'
        
        # Update attack history
        for attack in attack_history:
            if attack['node_id'] == node_id and attack['status'] == 'active':
                attack['status'] = 'resolved'
                attack['resolved_at'] = datetime.now().isoformat()
        
        # Log activity if this is a real user
        if 'username' in session:
            db.log_activity(
                session['username'], 
                'reset_node', 
                f"Reset node {node_id}"
            )
        
        log_system_event('node_reset', f"Node {node_id} has been reset")
        
        # Emit node reset event
        socketio.emit('node_reset', {
            'node_id': node_id,
            'timestamp': datetime.now().isoformat()
        })
        
        return jsonify({
            'status': 'success',
            'node_id': node_id
        })
    except Exception as e:
        log_system_event('node_reset', f"Node reset failed for {node_id}: {str(e)}", success=False)
        return jsonify({'error': 'An error occurred resetting the node'}), 500

@app.route('/api/reset_all', methods=['POST'])
def reset_all():
    try:
        global iot_nodes, attack_history, current_routes
        
        # Reset all nodes
        for node in iot_nodes:
            node['status'] = 'healthy'
        
        # Clear attack history and routes
        attack_history = []
        current_routes = {}
        
        # Log activity if this is a real user
        if 'username' in session:
            db.log_activity(
                session['username'], 
                'reset_all', 
                "Reset entire system"
            )
        
        log_system_event('system_reset', "Complete system reset performed")
        
        # Emit reset event
        socketio.emit('system_reset', {
            'timestamp': datetime.now().isoformat()
        })
        
        return jsonify({
            'status': 'success'
        })
    except Exception as e:
        log_system_event('system_reset', f"System reset failed: {str(e)}", success=False)
        return jsonify({'error': 'An error occurred resetting the system'}), 500

@app.route('/api/user_sensors')
def get_user_sensors():
    try:
        if 'username' not in session:
            return jsonify({'error': 'Not authenticated'}), 401
        
        username = session['username']
        
        # Get sensor IDs from database
        sensor_ids = db.get_user_sensors(username)
        
        # Get full sensor details
        user_sensors = []
        for sensor_id in sensor_ids:
            sensor = next((s for s in sensors if s['id'] == sensor_id), None)
            if sensor:
                user_sensors.append(sensor)
        
        return jsonify({
            'sensors': user_sensors
        })
    except Exception as e:
        log_system_event('api', f"User sensor API error for {session.get('username', 'unknown')}: {str(e)}", success=False)
        return jsonify({'error': 'Failed to fetch user sensors'}), 500

@app.route('/api/user_activities')
def get_user_activities():
    try:
        if 'username' not in session:
            return jsonify({'error': 'Not authenticated'}), 401
        
        username = session['username']
        
        # Get activities from database
        activities = db.get_user_activities(username)
        
        return jsonify({
            'activities': activities
        })
    except Exception as e:
        log_system_event('api', f"User activities API error for {session.get('username', 'unknown')}: {str(e)}", success=False)
        return jsonify({'error': 'Failed to fetch user activities'}), 500

@app.route('/api/node_details/<node_id>')
def get_node_details(node_id):
    try:
        # Find the node
        node = next((n for n in iot_nodes if n['id'] == node_id), None)
        if not node:
            return jsonify({'error': 'Node not found'}), 404
        
        # Get connections
        connected_nodes = []
        for connection_id in node['connections']:
            connected_node = next((n for n in iot_nodes if n['id'] == connection_id), None)
            if connected_node:
                connected_nodes.append({
                    'id': connected_node['id'],
                    'name': connected_node['name'],
                    'status': connected_node['status']
                })
        
        # Get connected sensors
        connected_sensors = []
        for sensor in sensors:
            if sensor['connected_to'] == node_id:
                connected_sensors.append(sensor)
        
        # Get connected users
        connected_users = []
        for user in users:
            if user['connected_to'] == node_id:
                connected_users.append({
                    'id': user['id'],
                    'name': user['name'],
                    'role': user.get('role', 'user')
                })
        
        # Get related attack history
        node_attacks = [attack for attack in attack_history if attack['node_id'] == node_id]
        
        # Generate status history
        status_history = []
        now = datetime.now().timestamp()
        
        # Start with healthy
        status_history.append({
            'status': 'healthy',
            'timestamp': (now - 86400) * 1000,  # 24 hours ago
            'duration': '24+ hours'
        })
        
        # Add events from attacks
        for attack in node_attacks:
            attack_time = datetime.fromisoformat(attack['timestamp']).timestamp() * 1000
            status_history.append({
                'status': 'compromised',
                'timestamp': attack_time,
                'reason': f"{attack['attack_type']} attack",
                'details': attack.get('details', {})
            })
            
            if attack['status'] == 'resolved' and 'resolved_at' in attack:
                resolved_time = datetime.fromisoformat(attack['resolved_at']).timestamp() * 1000
                status_history.append({
                    'status': 'healthy',
                    'timestamp': resolved_time,
                    'reason': 'Node reset'
                })
        
        # Sort by timestamp
        status_history.sort(key=lambda x: x['timestamp'])
        
        # Calculate durations
        for i in range(len(status_history) - 1):
            duration = status_history[i+1]['timestamp'] - status_history[i]['timestamp']
            # Convert to readable duration
            hours = int(duration / (1000 * 60 * 60))
            minutes = int((duration % (1000 * 60 * 60)) / (1000 * 60))
            status_history[i]['duration'] = f"{hours}h {minutes}m"
        
        return jsonify({
            'node': node,
            'connected_nodes': connected_nodes,
            'connected_sensors': connected_sensors,
            'connected_users': connected_users,
            'attack_history': node_attacks,
            'status_history': status_history
        })
    except Exception as e:
        log_system_event('api', f"Node details API error for {node_id}: {str(e)}", success=False)
        return jsonify({'error': 'Failed to fetch node details'}), 500

@app.route('/api/routes')
def get_routes():
    try:
        if 'username' not in session or session['role'] != 'admin':
            return jsonify({'error': 'Unauthorized'}), 403
        
        # Format routes data
        formatted_routes = []
        
        for route_id, route_data in current_routes.items():
            # Get user and sensor names
            user = next((u for u in users if u['id'] == route_data['user_id']), None)
            sensor = next((s for s in sensors if s['id'] == route_data['sensor_id']), None)
            
            formatted_route = {
                'id': route_id,
                'user': user['name'] if user else route_data['user_id'],
                'sensor': sensor['name'] if sensor else route_data['sensor_id'],
                'route': route_data['route'],
                'status': route_data['status'],
                'created_at': route_data['created_at'],
                'hash': route_data['hash'],
                'security_checks': route_data.get('security_checks', {})
            }
            
            # Add reroute info if available
            if 'rerouted' in route_data and route_data['rerouted']:
                formatted_route['rerouted'] = True
                formatted_route['rerouted_at'] = route_data['rerouted_at']
            
            # Add failure info if available
            if route_data['status'] == 'failed' and 'failed_at' in route_data:
                formatted_route['failed_at'] = route_data['failed_at']
                formatted_route['failure_reason'] = route_data.get('failure_reason', 'Unknown')
            
            formatted_routes.append(formatted_route)
        
        # Sort by creation time (newest first)
        formatted_routes.sort(key=lambda x: x['created_at'], reverse=True)
        
        return jsonify({
            'routes': formatted_routes
        })
    except Exception as e:
        log_system_event('api', f"Routes API error: {str(e)}", success=False)
        return jsonify({'error': 'Failed to fetch routes data'}), 500

if __name__ == '__main__':
    socketio.run(app, debug=True)
