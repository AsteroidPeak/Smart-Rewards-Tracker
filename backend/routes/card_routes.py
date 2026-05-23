"""
Card routes - CRUD operations for payment cards
"""

from flask import Blueprint, request, jsonify
from services.database import Database

# Create blueprint
card_bp = Blueprint('cards', __name__)

# Initialize database
db = Database()
db.connect()

@card_bp.route('/', methods=['GET'])
def get_all_cards():
    """
    GET /api/cards
    Returns all cards with member info
    """
    query = """
        SELECT 
            pc.card_id,
            pc.member_id,
            m.full_name AS member_name,
            pc.card_nickname,
            pc.issuing_bank,
            pc.last_four_digits,
            pc.annual_fee,
            pc.network_type,
            pc.card_status,
            pc.issue_date,
            pc.expiry_date,
            pc.special_benefits
        FROM PaymentCard pc
        INNER JOIN Member m ON pc.member_id = m.member_id
        ORDER BY pc.card_id DESC
    """
    
    cards = db.fetch_all(query)
    
    return jsonify({
        'success': True,
        'count': len(cards),
        'data': cards
    })

@card_bp.route('/member/<int:member_id>', methods=['GET'])
def get_member_cards(member_id):
    """
    GET /api/cards/member/1
    Returns all cards for a specific member
    
    VIVA EXPLANATION:
    Why separate endpoint? Because users need to see THEIR cards only.
    In real apps, this would be behind authentication.
    """
    query = """
        SELECT 
            card_id,
            card_nickname,
            issuing_bank,
            last_four_digits,
            annual_fee,
            network_type,
            card_status,
            special_benefits
        FROM PaymentCard
        WHERE member_id = %s AND card_status = 'active'
        ORDER BY card_nickname
    """
    
    cards = db.fetch_all(query, (member_id,))
    
    return jsonify({
        'success': True,
        'member_id': member_id,
        'count': len(cards),
        'data': cards
    })

@card_bp.route('/<int:card_id>', methods=['GET'])
def get_card(card_id):
    """
    GET /api/cards/1
    Returns single card with all details including benefit rules
    """
    # Get card details
    card_query = """
        SELECT 
            pc.*,
            m.full_name AS member_name,
            m.email_address
        FROM PaymentCard pc
        INNER JOIN Member m ON pc.member_id = m.member_id
        WHERE pc.card_id = %s
    """
    
    card = db.fetch_one(card_query, (card_id,))
    
    if not card:
        return jsonify({
            'success': False,
            'message': 'Card not found'
        }), 404
    
    # Get benefit rules for this card
    benefits_query = """
        SELECT 
            br.benefit_rule_id,
            et.category_name,
            br.cashback_rate,
            br.reward_category,
            br.monthly_cap,
            br.minimum_spend
        FROM BenefitRule br
        INNER JOIN ExpenseType et ON br.expense_type_id = et.expense_type_id
        WHERE br.card_id = %s
        ORDER BY br.cashback_rate DESC
    """
    
    benefits = db.fetch_all(benefits_query, (card_id,))
    
    # Combine card and benefits
    card['benefit_rules'] = benefits
    
    return jsonify({
        'success': True,
        'data': card
    })

@card_bp.route('/', methods=['POST'])
def create_card():
    """
    POST /api/cards
    Creates new payment card
    
    Body example:
    {
        "member_id": 1,
        "card_nickname": "HDFC Rewards Card",
        "issuing_bank": "HDFC Bank",
        "last_four_digits": "1234",
        "annual_fee": 500.00,
        "network_type": "Visa",
        "card_status": "active"
    }
    """
    data = request.get_json()
    
    # Validate required fields
    required_fields = ['member_id', 'card_nickname']
    for field in required_fields:
        if not data.get(field):
            return jsonify({
                'success': False,
                'message': f'{field} is required'
            }), 400
    
    query = """
        INSERT INTO PaymentCard (
            member_id,
            card_nickname,
            issuing_bank,
            last_four_digits,
            annual_fee,
            network_type,
            card_status,
            issue_date,
            expiry_date,
            special_benefits
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    
    params = (
        data['member_id'],
        data['card_nickname'],
        data.get('issuing_bank'),
        data.get('last_four_digits'),
        data.get('annual_fee', 0.00),
        data.get('network_type', 'Visa'),
        data.get('card_status', 'active'),
        data.get('issue_date'),
        data.get('expiry_date'),
        data.get('special_benefits')
    )
    
    rows_affected = db.execute_query(query, params)
    
    if rows_affected > 0:
        # Get the ID of newly created card
        last_id_query = "SELECT LAST_INSERT_ID() AS card_id"
        result = db.fetch_one(last_id_query)
        
        return jsonify({
            'success': True,
            'message': 'Card created successfully',
            'card_id': result['card_id']
        }), 201
    else:
        return jsonify({
            'success': False,
            'message': 'Failed to create card'
        }), 500

@card_bp.route('/<int:card_id>', methods=['PUT'])
def update_card(card_id):
    """
    PUT /api/cards/1
    Updates existing card
    """
    data = request.get_json()
    
    query = """
        UPDATE PaymentCard
        SET card_nickname = %s,
            issuing_bank = %s,
            last_four_digits = %s,
            annual_fee = %s,
            network_type = %s,
            card_status = %s,
            special_benefits = %s
        WHERE card_id = %s
    """
    
    params = (
        data.get('card_nickname'),
        data.get('issuing_bank'),
        data.get('last_four_digits'),
        data.get('annual_fee'),
        data.get('network_type'),
        data.get('card_status'),
        data.get('special_benefits'),
        card_id
    )
    
    rows_affected = db.execute_query(query, params)
    
    if rows_affected > 0:
        return jsonify({
            'success': True,
            'message': 'Card updated successfully'
        })
    else:
        return jsonify({
            'success': False,
            'message': 'Card not found or no changes made'
        }), 404

@card_bp.route('/<int:card_id>', methods=['DELETE'])
def delete_card(card_id):
    """
    DELETE /api/cards/1
    Deletes card
    
    Note: Will fail if purchases exist (ON DELETE RESTRICT)
    """
    query = "DELETE FROM PaymentCard WHERE card_id = %s"
    
    try:
        rows_affected = db.execute_query(query, (card_id,))
        
        if rows_affected > 0:
            return jsonify({
                'success': True,
                'message': 'Card deleted successfully'
            })
        else:
            return jsonify({
                'success': False,
                'message': 'Card not found'
            }), 404
    except Exception as e:
        return jsonify({
            'success': False,
            'message': 'Cannot delete card with existing purchases. Close card instead.',
            'error': str(e)
        }), 400

@card_bp.route('/<int:card_id>/benefits', methods=['POST'])
def add_benefit_rule(card_id):
    """
    POST /api/cards/1/benefits
    Adds a benefit rule to a card
    
    Body example:
    {
        "expense_type_id": 1,
        "cashback_rate": 0.05,
        "reward_category": "cashback",
        "monthly_cap": 1000.00
    }
    
    VIVA EXPLANATION:
    Why separate endpoint? RESTful design principle.
    Benefit rules are a sub-resource of cards.
    """
    data = request.get_json()
    
    # Validate required fields
    if not data.get('expense_type_id') or not data.get('cashback_rate'):
        return jsonify({
            'success': False,
            'message': 'expense_type_id and cashback_rate are required'
        }), 400
    
    query = """
        INSERT INTO BenefitRule (
            card_id,
            expense_type_id,
            cashback_rate,
            reward_category,
            monthly_cap,
            minimum_spend
        ) VALUES (%s, %s, %s, %s, %s, %s)
    """
    
    params = (
        card_id,
        data['expense_type_id'],
        data['cashback_rate'],
        data.get('reward_category', 'cashback'),
        data.get('monthly_cap'),
        data.get('minimum_spend', 0.00)
    )
    
    rows_affected = db.execute_query(query, params)
    
    if rows_affected > 0:
        return jsonify({
            'success': True,
            'message': 'Benefit rule added successfully'
        }), 201
    else:
        return jsonify({
            'success': False,
            'message': 'Failed to add benefit rule'
        }), 500
