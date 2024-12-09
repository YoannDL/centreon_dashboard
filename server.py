from flask import Flask, jsonify, request, render_template
import random
import datetime

app = Flask(__name__, static_folder='static', template_folder='templates')

# Generate mock service data
def generate_service(id):
    duration_seconds = random.randint(600, 3600)  # Between 10 minutes and 1 hour
    duration = str(datetime.timedelta(seconds=duration_seconds))  # Format as HH:MM:SS
    return {
        "id": id,
        "host": {
            "name": f"Host-{id % 3 + 1}",
            "alias": f"Alias-{id}",
            "address": f"192.168.1.{id}",
            "state": random.choice(["UP", "DOWN"]),
        },
        "service": {
            "display_name": f"Service-{id}",
            "description": f"Description for Service-{id}",
            "state": random.choice(["OK", "CRITICAL", "WARNING"]),
            "output": f"Output for Service-{id}",
            "duration": duration,
        },
    }

# Generate 100 mock services
services = [generate_service(i) for i in range(1, 101)]

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/services', methods=['GET'])
def get_services():
    host = request.args.get('host', '')
    states = request.args.get('states', '')
    states = states.split(',') if states else []  # Split the states only if provided
    search = request.args.get('search', '').lower()
    page = int(request.args.get('page', 1))
    limit = int(request.args.get('limit', 10))

    filtered_services = [
        service
        for service in services
        if (host == '' or service['host']['name'] == host)
        and (not states or service['service']['state'] in states)
        and (search in service['host']['name'].lower() or search in service['service']['display_name'].lower())
    ]

    start = (page - 1) * limit
    end = start + limit
    paginated_services = filtered_services[start:end]

    return jsonify({
        "result": paginated_services,
        "meta": {
            "total": len(filtered_services),
            "page": page,
            "limit": limit
        }
    })



if __name__ == '__main__':
    app.run(debug=True)
