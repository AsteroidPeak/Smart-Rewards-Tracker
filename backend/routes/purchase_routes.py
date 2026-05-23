"""
Purchase routes - CRUD operations for transactions
This is where the optimization magic happens!
"""

from flask import Blueprint, request, jsonify
from services.database import Database
from datetime import datetime

# Create blueprint
purchase_bp = Blueprint('purchases', __name__)

# Initialize database
db = Database()
db.connect()

@purchase_bp.route('/', methods=['GET'])
def get_all_purchases():
    """
    GET /api/purchases
    Returns all purchases with calculated optimization data
    """
    query = """
        SELECT 
            p.purchase_id,
            m.full_name AS member_name,
            c.card_nickname AS card_used,
            et.category_name AS category,
            p.merchant_name,
            p.purchase_amount,
            p.purchase_date,
            p.cashback_earned,
            oc.card_nickname AS should_have_used,
            p.missed_cashback,
            p.transaction_notes
        FROM Purchase p
        INNER JOIN Member m ON p.member_id = m.member_id
        INNER JOIN PaymentCard c ON p.card_id = c.card_id
        LEFT JOIN ExpenseType et ON p.expense_type_id = et.expense_type_id
        LEFT JOIN PaymentCard oc ON p.optimal_card_id = oc.card_id
        ORDER BY p.purchase_date DESC
        LIMIT 100
    """
    
    purchases = db.fetch_all(query)
    
    return jsonify({
        'success': True,
        'count': len(purchases),
        'data': purchases
    })

@purchase_bp.route('/member/<int:member_id>', methods=['GET'])
def get_member_purchases(member_id):
    """
    GET /api/purchases/member/1
    Returns all purchases for a specific member
    
    Optional query params:
    - start_date: YYYY-MM-DD
    - end_date: YYYY-MM-DD
    - category: expense_type_id
    """
    # Get query parameters
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    category = request.args.get('category')
    
    # Build dynamic query
    query = """
        SELECT 
            p.purchase_id,
            c.card_nickname AS card_used,
            et.category_name AS category,
            p.merchant_name,
            p.purchase_amount,
            p.purchase_date,
            p.cashback_earned,
            oc.card_nickname AS optimal_card,
            p.missed_cashback
        FROM Purchase p
        INNER JOIN PaymentCard c ON p.card_id = c.card_id
        LEFT JOIN ExpenseType et ON p.expense_type_id = et.expense_type_id
        LEFT JOIN PaymentCard oc ON p.optimal_card_id = oc.card_id
        WHERE p.member_id = %s
    """
    
    params = [member_id]
    
    # Add date filters if provided
    if start_date:
        query += " AND p.purchase_date >= %s"
        params.append(start_date)
    
    if end_date:
        query += " AND p.purchase_date <= %s"
        params.append(end_date)
    
    if category:
        query += " AND p.expense_type_id = %s"
        params.append(category)
    
    query += " ORDER BY p.purchase_date DESC"
    
    purchases = db.fetch_all(query, tuple(params))
    
    # Calculate summary statistics
    total_spent = sum(p['purchase_amount'] for p in purchases)
    total_earned = sum(p['cashback_earned'] for p in purchases)
    total_missed = sum(p['missed_cashback'] for p in purchases)
    
    return jsonify({
        'success': True,
        'member_id': member_id,
        'count': len(purchases),
        'summary': {
            'total_spent': float(total_spent),
            'total_cashback_earned': float(total_earned),
            'total_cashback_missed': float(total_missed),
            'optimization_rate': round((total_earned / (total_earned + total_missed) * 100) if (total_earned + total_missed) > 0 else 0, 2)
        },
        'data': purchases
    })

@purchase_bp.route('/<int:purchase_id>', methods=['GET'])
def get_purchase(purchase_id):
    """
    GET /api/purchases/1
    Returns single purchase with full details
    """
    query = """
        SELECT 
            p.*,
            m.full_name AS member_name,
            c.card_nickname AS card_used,
            c.annual_fee AS card_annual_fee,
            et.category_name AS category,
            oc.card_nickname AS optimal_card
        FROM Purchase p
        INNER JOIN Member m ON p.member_id = m.member_id
        INNER JOIN PaymentCard c ON p.card_id = c.card_id
        LEFT JOIN ExpenseType et ON p.expense_type_id = et.expense_type_id
        LEFT JOIN PaymentCard oc ON p.optimal_card_id = oc.card_id
        WHERE p.purchase_id = %s
    """
    
    purchase = db.fetch_one(query, (purchase_id,))
    
    if purchase:
        return jsonify({
            'success': True,
            'data': purchase
        })
    else:
        return jsonify({
            'success': False,
            'message': 'Purchase not found'
        }), 404

@purchase_bp.route('/', methods=['POST'])
def create_purchase():
    """
    POST /api/purchases
    Creates new purchase
    
    Body example:
    {
        "member_id": 1,
        "card_id": 1,
        "merchant_name": "DMart Supermarket",
        "purchase_amount": 2500.00,
        "purchase_date": "2025-05-15",
        "transaction_notes": "Monthly groceries"
    }
    
    IMPORTANT: Triggers will auto-calculate:
    - expense_type_id (from merchant name)
    - cashback_earned
    - optimal_card_id
    - missed_cashback
    
    VIVA EXPLANATION:
    This is the core of our optimization system.
    When user records a purchase, database triggers automatically:
    1. Categorize the transaction (auto_categorize trigger)
    2. Calculate cashback earned (calculate_cashback trigger)
    3. Find which card would've been better (find_optimal_card procedure)
    4. Calculate missed opportunity (missed_cashback field)
    """
    data = request.get_json()
    
    # Validate required fields
    required_fields = ['member_id', 'card_id', 'merchant_name', 'purchase_amount']
    for field in required_fields:
        if not data.get(field):
            return jsonify({
                'success': False,
                'message': f'{field} is required'
            }), 400
    
    # Insert purchase (triggers will handle calculations)
    query = """
        INSERT INTO Purchase (
            member_id,
            card_id,
            merchant_name,
            purchase_amount,
            purchase_date,
            transaction_notes
        ) VALUES (%s, %s, %s, %s, %s, %s)
    """
    
    params = (
        data['member_id'],
        data['card_id'],
        data['merchant_name'],
        data['purchase_amount'],
        data.get('purchase_date', datetime.now().strftime('%Y-%m-%d')),
        data.get('transaction_notes')
    )
    
    rows_affected = db.execute_query(query, params)
    
    if rows_affected > 0:
        # Get the newly created purchase with all calculated fields
        last_id_query = "SELECT LAST_INSERT_ID() AS purchase_id"
        result = db.fetch_one(last_id_query)
        purchase_id = result['purchase_id']
        
        # Fetch complete purchase details
        purchase_query = """
            SELECT 
                p.*,
                et.category_name,
                oc.card_nickname AS optimal_card
            FROM Purchase p
            LEFT JOIN ExpenseType et ON p.expense_type_id = et.expense_type_id
            LEFT JOIN PaymentCard oc ON p.optimal_card_id = oc.card_id
            WHERE p.purchase_id = %s
        """
        
        purchase = db.fetch_one(purchase_query, (purchase_id,))
        
        return jsonify({
            'success': True,
            'message': 'Purchase recorded successfully',
            'data': purchase
        }), 201
    else:
        return jsonify({
            'success': False,
            'message': 'Failed to create purchase'
        }), 500

@purchase_bp.route('/<int:purchase_id>', methods=['PUT'])
def update_purchase(purchase_id):
    """
    PUT /api/purchases/1
    Updates existing purchase
    
    Note: Triggers will recalculate optimization when updated
    """
    data = request.get_json()
    
    query = """
        UPDATE Purchase
        SET merchant_name = %s,
            purchase_amount = %s,
            purchase_date = %s,
            transaction_notes = %s
        WHERE purchase_id = %s
    """
    
    params = (
        data.get('merchant_name'),
        data.get('purchase_amount'),
        data.get('purchase_date'),
        data.get('transaction_notes'),
        purchase_id
    )
    
    rows_affected = db.execute_query(query, params)
    
    if rows_affected > 0:
        return jsonify({
            'success': True,
            'message': 'Purchase updated successfully'
        })
    else:
        return jsonify({
            'success': False,
            'message': 'Purchase not found or no changes made'
        }), 404

@purchase_bp.route('/<int:purchase_id>', methods=['DELETE'])
def delete_purchase(purchase_id):
    """
    DELETE /api/purchases/1
    Deletes purchase
    """
    query = "DELETE FROM Purchase WHERE purchase_id = %s"
    
    rows_affected = db.execute_query(query, (purchase_id,))
    
    if rows_affected > 0:
        return jsonify({
            'success': True,
            'message': 'Purchase deleted successfully'
        })
    else:
        return jsonify({
            'success': False,
            'message': 'Purchase not found'
        }), 404

@purchase_bp.route('/categories', methods=['GET'])
def get_categories():
    """
    GET /api/purchases/categories
    Returns all expense categories
    Helper endpoint for dropdowns in frontend
    """
    query = """
        SELECT 
            expense_type_id,
            category_name,
            category_description
        FROM ExpenseType
        ORDER BY category_name
    """
    
    categories = db.fetch_all(query)
    
    return jsonify({
        'success': True,
        'count': len(categories),
        'data': categories
    })
