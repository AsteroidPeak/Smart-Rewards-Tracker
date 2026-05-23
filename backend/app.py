"""
Main Flask application
Entry point for the backend server
"""

from flask import Flask, jsonify
from flask_cors import CORS
from services.database import Database

# Import route blueprints
from routes.member_routes import member_bp
from routes.card_routes import card_bp
from routes.purchase_routes import purchase_bp
from routes.analytics_routes import analytics_bp

# Create Flask app
app = Flask(__name__)

# Enable CORS (allows frontend to call backend)
CORS(app)

# Initialize database
db = Database()

# Register route blueprints
app.register_blueprint(member_bp, url_prefix='/api/members')
app.register_blueprint(card_bp, url_prefix='/api/cards')
app.register_blueprint(purchase_bp, url_prefix='/api/purchases')
app.register_blueprint(analytics_bp, url_prefix='/api/analytics')

@app.route('/')
def home():
    """Home endpoint - shows API is running"""
    return jsonify({
        'message': 'Smart Rewards Tracker API',
        'version': '1.0',
        'status': 'running'
    })

@app.route('/api/health')
def health():
    """Health check endpoint"""
    db_connected = db.connect()
    db.disconnect()
    
    return jsonify({
        'api_status': 'healthy',
        'database_status': 'connected' if db_connected else 'disconnected'
    })

if __name__ == '__main__':
    # Connect to database on startup
    if db.connect():
        print("Starting Flask server...")
        app.run(debug=True, port=5000)
    else:
        print("Failed to connect to database. Server not started.")
