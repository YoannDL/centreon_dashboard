from flask import Flask, jsonify, request, abort, render_template
from flask_cors import CORS
import random
import datetime
import string
import os

# Flask app setup
app = Flask(__name__, static_folder='static', template_folder='templates')
CORS(app)

# Configuration
TOTAL_DOWNTIMES = int(os.getenv('TOTAL_DOWNTIMES', 100))
TOTAL_HOSTS = int(os.getenv('TOTAL_HOSTS', 10))

# Helper Functions
def random_string(length=10):
    """Generate a random string of letters and digits."""
    return ''.join(random.choices(string.ascii_letters + string.digits, k=length))

def generate_downtime(id):
    """Generate a single downtime entry."""
    entry_time = datetime.datetime.now() - datetime.timedelta(seconds=random.randint(100, 3600))
    duration = random.randint(100, 3600)
    start_time = entry_time + datetime.timedelta(seconds=random.randint(0, 300))
    end_time = start_time + datetime.timedelta(seconds=duration)
    host_id = random.randint(1, TOTAL_HOSTS)
    return {
        "id": id,
        "entry_time": entry_time.isoformat() + 'Z',
        "comment": random.choice(["Scheduled maintenance", "Unexpected outage", "System upgrade"]),
        "duration": duration,
        "start_time": start_time.isoformat() + 'Z',
        "end_time": end_time.isoformat() + 'Z',
        "host": {
            "id": host_id,
            "name": f"Host-{host_id}",
            "alias": random_string(),
            "address": f"192.168.1.{host_id}",
            "display_name": random_string(),
            "state": random.choice(["UP", "DOWN"])
        },
        "is_cancelled": random.choice([True, False]),
        "is_fixed": random.choice([True, False])
    }

# Generate initial mock data
downtimes = [generate_downtime(i) for i in range(1, TOTAL_DOWNTIMES + 1)]

@app.route('/')
def home():
    """Serve the main dashboard page."""
    return render_template('index.html')

@app.route('/downtimes', methods=['GET'])
def get_downtimes():
    """Retrieve all downtimes with optional search and pagination."""
    search = request.args.get('search', '').lower()
    limit = int(request.args.get('limit', 10))
    page = int(request.args.get('page', 1))

    # Filter data based on search query
    filtered_downtimes = [
        downtime for downtime in downtimes
        if search in downtime['comment'].lower()
    ] if search else downtimes

    # Paginate the results
    start = (page - 1) * limit
    end = start + limit
    paginated_downtimes = filtered_downtimes[start:end]

    return jsonify({
        "result": paginated_downtimes,
        "meta": {
            "page": page,
            "limit": limit,
            "total": len(filtered_downtimes)
        }
    })

@app.route('/downtime/<int:id>', methods=['GET'])
def get_downtime(id):
    """Retrieve a single downtime by its ID."""
    downtime = next((d for d in downtimes if d['id'] == id), None)
    if not downtime:
        abort(404, description="Downtime not found")
    return jsonify(downtime)

@app.route('/downtime/<int:id>/cancel', methods=['POST'])
def cancel_downtime(id):
    """Cancel a downtime by ID."""
    downtime = next((d for d in downtimes if d['id'] == id), None)
    if not downtime:
        abort(404, description="Downtime not found")
    if downtime['is_cancelled']:
        return jsonify({"message": "Downtime already cancelled"}), 400
    downtime['is_cancelled'] = True
    return jsonify({"message": "Downtime cancelled successfully"})

if __name__ == '__main__':
    app.run(debug=True)
