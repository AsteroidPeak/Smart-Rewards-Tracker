"""
Member routes - CRUD operations for members
"""

from flask import Blueprint, request, jsonify
from services.database import Database

# Create blueprint
member_bp = Blueprint('members', __name__)

# Initialize database
db = Database()
db.connect()

@member_bp.route('/', methods=['GET'])
def get_all_members():
    """
    GET /api/members
    Returns all members
    """
    query = """
        SELECT 
            member_id,
            full_name,
            email_address,
            phone_number,
            total_cashback_earned,
            signup_date
        FROM Member
        ORDER BY signup_date DESC
    """
    
    members = db.fetch_all(query)
    
    return jsonify({
        'success': True,
        'count': len(members),
        'data': members
    })

@member_bp.route('/<int:member_id>', methods=['GET'])
def get_member(member_id):
    """
    GET /api/members/1
    Returns single member by ID
    """
    query = """
        SELECT 
            member_id,
            full_name,
            email_address,
            phone_number,
            total_cashback_earned,
            signup_date
        FROM Member
        WHERE member_id = %s
    """
    
    member = db.fetch_one(query, (member_id,))
    
    if member:
        return jsonify({
            'success': True,
            'data': member
        })
    else:
        return jsonify({
            'success': False,
            'message': 'Member not found'
        }), 404

@member_bp.route('/', methods=['POST'])
def create_member():
    """
    POST /api/members
    Creates new member
    Body: {
        "full_name": "John Doe",
        "email_address": "john@email.com",
        "phone_number": "9876543210"
    }
    """
    data = request.get_json()
    
    # Validate required fields
    if not data.get('full_name') or not data.get('email_address'):
        return jsonify({
            'success': False,
            'message': 'full_name and email_address are required'
        }), 400
    
    query = """
        INSERT INTO Member (full_name, email_address, phone_number)
        VALUES (%s, %s, %s)
    """
    
    params = (
        data['full_name'],
        data['email_address'],
        data.get('phone_number')
    )
    
    rows_affected = db.execute_query(query, params)
    
    if rows_affected > 0:
        return jsonify({
            'success': True,
            'message': 'Member created successfully'
        }), 201
    else:
        return jsonify({
            'success': False,
            'message': 'Failed to create member'
        }), 500

@member_bp.route('/<int:member_id>', methods=['PUT'])
def update_member(member_id):
    """
    PUT /api/members/1
    Updates existing member
    """
    data = request.get_json()
    
    query = """
        UPDATE Member
        SET full_name = %s,
            email_address = %s,
            phone_number = %s
        WHERE member_id = %s
    """
    
    params = (
        data.get('full_name'),
        data.get('email_address'),
        data.get('phone_number'),
        member_id
    )
    
    rows_affected = db.execute_query(query, params)
    
    if rows_affected > 0:
        return jsonify({
            'success': True,
            'message': 'Member updated successfully'
        })
    else:
        return jsonify({
            'success': False,
            'message': 'Member not found or no changes made'
        }), 404

@member_bp.route('/<int:member_id>', methods=['DELETE'])
def delete_member(member_id):
    """
    DELETE /api/members/1
    Deletes member (and cascades to cards/purchases)
    """
    query = "DELETE FROM Member WHERE member_id = %s"
    
    rows_affected = db.execute_query(query, (member_id,))
    
    if rows_affected > 0:
        return jsonify({
            'success': True,
            'message': 'Member deleted successfully'
        })
    else:
        return jsonify({
            'success': False,
            'message': 'Member not found'
        }), 404
