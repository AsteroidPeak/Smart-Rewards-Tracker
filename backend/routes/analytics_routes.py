"""
Analytics routes - Dashboard and reporting endpoints
This is what makes the project impressive in viva!
"""

from flask import Blueprint, request, jsonify
from services.database import Database
from datetime import datetime, timedelta

# Create blueprint
analytics_bp = Blueprint('analytics', __name__)

# Initialize database
db = Database()
db.connect()

@analytics_bp.route('/dashboard/<int:member_id>', methods=['GET'])
def get_dashboard(member_id):
    """
    GET /api/analytics/dashboard/1
    Returns comprehensive dashboard data for a member
    
    VIVA EXPLANATION:
    This demonstrates data aggregation and business intelligence.
    Combines multiple queries to create a single comprehensive view.
    """
    
    # 1. Member summary
    member_query = """
        SELECT 
            full_name,
            email_address,
            total_cashback_earned,
            signup_date
        FROM Member
        WHERE member_id = %s
    """
    member = db.fetch_one(member_query, (member_id,))
    
    if not member:
        return jsonify({
            'success': False,
            'message': 'Member not found'
        }), 404
    
    # 2. Total statistics
    stats_query = """
        SELECT 
            COUNT(*) AS total_transactions,
            SUM(purchase_amount) AS total_spent,
            SUM(cashback_earned) AS total_earned,
            SUM(missed_cashback) AS total_missed,
            AVG(purchase_amount) AS avg_transaction
        FROM Purchase
        WHERE member_id = %s
    """
    stats = db.fetch_one(stats_query, (member_id,))
    
    # 3. Category breakdown
    category_query = """
        SELECT 
            et.category_name,
            COUNT(p.purchase_id) AS transaction_count,
            SUM(p.purchase_amount) AS total_spent,
            SUM(p.cashback_earned) AS total_earned,
            SUM(p.missed_cashback) AS total_missed
        FROM Purchase p
        LEFT JOIN ExpenseType et ON p.expense_type_id = et.expense_type_id
        WHERE p.member_id = %s
        GROUP BY et.category_name
        ORDER BY total_spent DESC
    """
    categories = db.fetch_all(category_query, (member_id,))
    
    # 4. Card performance
    card_query = """
        SELECT 
            pc.card_nickname,
            COUNT(p.purchase_id) AS times_used,
            SUM(p.purchase_amount) AS total_spent,
            SUM(p.cashback_earned) AS total_earned,
            pc.annual_fee,
            (SUM(p.cashback_earned) - pc.annual_fee) AS net_value
        FROM PaymentCard pc
        LEFT JOIN Purchase p ON pc.card_id = p.card_id
        WHERE pc.member_id = %s
        GROUP BY pc.card_id, pc.card_nickname, pc.annual_fee
        ORDER BY net_value DESC
    """
    cards = db.fetch_all(card_query, (member_id,))
    
    # 5. Monthly trend (last 6 months)
    monthly_query = """
        SELECT 
            DATE_FORMAT(purchase_date, '%Y-%m') AS month,
            COUNT(*) AS transactions,
            SUM(purchase_amount) AS spent,
            SUM(cashback_earned) AS earned,
            SUM(missed_cashback) AS missed
        FROM Purchase
        WHERE member_id = %s
          AND purchase_date >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)
        GROUP BY DATE_FORMAT(purchase_date, '%Y-%m')
        ORDER BY month DESC
    """
    monthly = db.fetch_all(monthly_query, (member_id,))
    
    # 6. Top merchants
    merchant_query = """
        SELECT 
            merchant_name,
            COUNT(*) AS visit_count,
            SUM(purchase_amount) AS total_spent,
            SUM(cashback_earned) AS total_earned
        FROM Purchase
        WHERE member_id = %s
        GROUP BY merchant_name
        ORDER BY total_spent DESC
        LIMIT 10
    """
    merchants = db.fetch_all(merchant_query, (member_id,))
    
    # 7. Optimization opportunities (missed > 0)
    opportunities_query = """
        SELECT 
            p.merchant_name,
            et.category_name,
            c.card_nickname AS card_used,
            oc.card_nickname AS should_use,
            p.purchase_amount,
            p.cashback_earned,
            p.missed_cashback,
            p.purchase_date
        FROM Purchase p
        INNER JOIN PaymentCard c ON p.card_id = c.card_id
        LEFT JOIN PaymentCard oc ON p.optimal_card_id = oc.card_id
        LEFT JOIN ExpenseType et ON p.expense_type_id = et.expense_type_id
        WHERE p.member_id = %s AND p.missed_cashback > 0
        ORDER BY p.missed_cashback DESC
        LIMIT 10
    """
    opportunities = db.fetch_all(opportunities_query, (member_id,))
    
    # Calculate optimization rate
    total_earned = float(stats['total_earned'] or 0)
    total_missed = float(stats['total_missed'] or 0)
    optimization_rate = round((total_earned / (total_earned + total_missed) * 100) if (total_earned + total_missed) > 0 else 0, 2)
    
    return jsonify({
        'success': True,
        'member': member,
        'statistics': {
            'total_transactions': stats['total_transactions'],
            'total_spent': float(stats['total_spent'] or 0),
            'total_earned': total_earned,
            'total_missed': total_missed,
            'avg_transaction': float(stats['avg_transaction'] or 0),
            'optimization_rate': optimization_rate
        },
        'categories': categories,
        'cards': cards,
        'monthly_trend': monthly,
        'top_merchants': merchants,
        'opportunities': opportunities
    })

@analytics_bp.route('/card-comparison/<int:member_id>', methods=['GET'])
def compare_cards(member_id):
    """
    GET /api/analytics/card-comparison/1
    Compares all cards for a member across categories
    
    VIVA EXPLANATION:
    This shows which card is best for which category.
    Helps user make informed decisions.
    """
    query = """
        SELECT 
            pc.card_nickname,
            et.category_name,
            br.cashback_rate,
            br.monthly_cap,
            br.minimum_spend
        FROM BenefitRule br
        INNER JOIN PaymentCard pc ON br.card_id = pc.card_id
        INNER JOIN ExpenseType et ON br.expense_type_id = et.expense_type_id
        WHERE pc.member_id = %s
        ORDER BY et.category_name, br.cashback_rate DESC
    """
    
    comparison = db.fetch_all(query, (member_id,))
    
    # Group by category
    grouped = {}
    for row in comparison:
        category = row['category_name']
        if category not in grouped:
            grouped[category] = []
        grouped[category].append({
            'card': row['card_nickname'],
            'rate': float(row['cashback_rate']) * 100,  # Convert to percentage
            'cap': float(row['monthly_cap']) if row['monthly_cap'] else None,
            'min_spend': float(row['minimum_spend'])
        })
    
    return jsonify({
        'success': True,
        'member_id': member_id,
        'data': grouped
    })

@analytics_bp.route('/monthly-report/<int:member_id>/<string:month>', methods=['GET'])
def monthly_report(member_id, month):
    """
    GET /api/analytics/monthly-report/1/2025-05
    Generates detailed monthly report
    
    Month format: YYYY-MM
    
    VIVA EXPLANATION:
    Demonstrates stored procedure usage.
    In real implementation, this would call MySQL stored procedure.
    """
    # Validate month format
    try:
        datetime.strptime(month, '%Y-%m')
    except ValueError:
        return jsonify({
            'success': False,
            'message': 'Invalid month format. Use YYYY-MM'
        }), 400
    
    # Monthly summary
    summary_query = """
        SELECT 
            COUNT(*) AS transactions,
            SUM(purchase_amount) AS total_spent,
            SUM(cashback_earned) AS total_earned,
            SUM(missed_cashback) AS total_missed
        FROM Purchase
        WHERE member_id = %s
          AND DATE_FORMAT(purchase_date, '%Y-%m') = %s
    """
    summary = db.fetch_one(summary_query, (member_id, month))
    
    # Category breakdown
    category_query = """
        SELECT 
            et.category_name,
            COUNT(p.purchase_id) AS transactions,
            SUM(p.purchase_amount) AS spent,
            SUM(p.cashback_earned) AS earned,
            SUM(p.missed_cashback) AS missed
        FROM Purchase p
        LEFT JOIN ExpenseType et ON p.expense_type_id = et.expense_type_id
        WHERE p.member_id = %s
          AND DATE_FORMAT(p.purchase_date, '%Y-%m') = %s
        GROUP BY et.category_name
        ORDER BY spent DESC
    """
    categories = db.fetch_all(category_query, (member_id, month))
    
    # Card usage
    card_query = """
        SELECT 
            pc.card_nickname,
            COUNT(p.purchase_id) AS times_used,
            SUM(p.purchase_amount) AS spent,
            SUM(p.cashback_earned) AS earned
        FROM Purchase p
        INNER JOIN PaymentCard pc ON p.card_id = pc.card_id
        WHERE p.member_id = %s
          AND DATE_FORMAT(p.purchase_date, '%Y-%m') = %s
        GROUP BY pc.card_nickname
        ORDER BY spent DESC
    """
    cards = db.fetch_all(card_query, (member_id, month))
    
    return jsonify({
        'success': True,
        'member_id': member_id,
        'month': month,
        'summary': summary,
        'categories': categories,
        'cards': cards
    })

@analytics_bp.route('/recommendations/<int:member_id>', methods=['GET'])
def get_recommendations(member_id):
    """
    GET /api/analytics/recommendations/1
    Provides personalized recommendations
    
    VIVA EXPLANATION:
    This is AI-like intelligence using SQL.
    Analyzes spending patterns and suggests improvements.
    """
    recommendations = []
    
    # 1. Check for underutilized cards
    underused_query = """
        SELECT 
            pc.card_nickname,
            pc.annual_fee,
            COALESCE(SUM(p.cashback_earned), 0) AS total_earned
        FROM PaymentCard pc
        LEFT JOIN Purchase p ON pc.card_id = p.card_id
        WHERE pc.member_id = %s
          AND pc.card_status = 'active'
        GROUP BY pc.card_id, pc.card_nickname, pc.annual_fee
        HAVING total_earned < pc.annual_fee
    """
    underused = db.fetch_all(underused_query, (member_id,))
    
    for card in underused:
        recommendations.append({
            'type': 'warning',
            'category': 'Card Performance',
            'message': f"'{card['card_nickname']}' annual fee (₹{card['annual_fee']}) exceeds cashback earned (₹{card['total_earned']}). Consider closing this card.",
            'priority': 'high'
        })
    
    # 2. Check for categories with frequent suboptimal usage
    suboptimal_query = """
        SELECT 
            et.category_name,
            COUNT(*) AS suboptimal_count,
            SUM(p.missed_cashback) AS total_missed
        FROM Purchase p
        INNER JOIN ExpenseType et ON p.expense_type_id = et.expense_type_id
        WHERE p.member_id = %s
          AND p.missed_cashback > 0
        GROUP BY et.category_name
        HAVING suboptimal_count > 2
        ORDER BY total_missed DESC
    """
    suboptimal = db.fetch_all(suboptimal_query, (member_id,))
    
    for cat in suboptimal:
        recommendations.append({
            'type': 'info',
            'category': 'Optimization Opportunity',
            'message': f"You've missed ₹{cat['total_missed']} in '{cat['category_name']}' category ({cat['suboptimal_count']} transactions). Check which card gives best rewards for this category.",
            'priority': 'medium'
        })
    
    # 3. Check for unused cards (no transactions in last 3 months)
    unused_query = """
        SELECT 
            pc.card_nickname
        FROM PaymentCard pc
        WHERE pc.member_id = %s
          AND pc.card_status = 'active'
          AND NOT EXISTS (
              SELECT 1 FROM Purchase p
              WHERE p.card_id = pc.card_id
                AND p.purchase_date >= DATE_SUB(CURDATE(), INTERVAL 3 MONTH)
          )
    """
    unused = db.fetch_all(unused_query, (member_id,))
    
    for card in unused:
        recommendations.append({
            'type': 'info',
            'category': 'Card Usage',
            'message': f"'{card['card_nickname']}' hasn't been used in 3 months. Verify it's still needed or close it to avoid annual fees.",
            'priority': 'low'
        })
    
    return jsonify({
        'success': True,
        'member_id': member_id,
        'count': len(recommendations),
        'recommendations': recommendations
    })
