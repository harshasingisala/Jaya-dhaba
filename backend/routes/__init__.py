from .admin import bp as admin_bp
from .auth import bp as auth_bp
from .chat import bp as chat_bp
from .menu import bp as menu_bp
from .orders import bp as orders_bp
from .kitchen import bp as kitchen_bp
from .tables import bp as tables_bp
from .waiter import bp as waiter_bp
from .payments import bp as payments_bp
from .qr_sessions import bp as qr_sessions_bp
from .reservations import bp as reservations_bp
from .sse import bp as sse_bp
from .staff import bp as staff_bp
from .roles import bp as roles_bp
from .features import api_bp as features_api_bp, seo_bp
from .pos import pos_bp
from .kots import bp as kots_bp
from .inventory import bp as inventory_bp
from .recipes import bp as recipes_bp
from .procurement import bp as procurement_bp
# Phase 3C — Customer 360, Loyalty, Campaigns, Growth
from .customers import bp as customers_bp
from .loyalty import bp as loyalty_bp
from .coupons import bp as coupons_bp
from .campaigns import bp as campaigns_bp
from .segments import bp as segments_bp
from .growth import bp as growth_bp
# Phase 3D — Omnichannel, Kitchen Matrix, Delivery, JayaAI, Reconciliation
from .omnichannel import omnichannel_bp
from .reconciliation import reconciliation_bp
from .kitchen_matrix import kitchen_matrix_bp
from .delivery import delivery_bp
from .jaya_ai import jaya_ai_bp
# Phase 4 — Enterprise SaaS, Central Kitchen, Multi-Outlet, Workforce, Developer Platform, Finance
from .enterprise import enterprise_bp
from .central_kitchen import ck_bp
from .saas import saas_bp
from .workforce import workforce_bp
from .developer import developer_bp
from .finance import finance_bp
# Phase 3D — Aggregator Webhooks
from .webhooks import bp as webhooks_bp
# Phase 4 — JayaAI, Voice POS
from .ai import ai_bp
from .voice import voice_bp
# Phase 4.7 — Offline POS & Hardware Sync
from .offline_sync import offline_sync_bp


def register_blueprints(app):
    app.register_blueprint(auth_bp)
    app.register_blueprint(kitchen_bp)
    app.register_blueprint(kots_bp)
    app.register_blueprint(menu_bp)
    app.register_blueprint(orders_bp)
    app.register_blueprint(pos_bp)
    app.register_blueprint(tables_bp)
    app.register_blueprint(qr_sessions_bp)
    app.register_blueprint(waiter_bp)
    app.register_blueprint(payments_bp)
    app.register_blueprint(reservations_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(staff_bp)
    app.register_blueprint(roles_bp)
    app.register_blueprint(sse_bp)
    # Phase 3C — Customer 360, Loyalty, Campaigns, Growth
    app.register_blueprint(customers_bp)
    app.register_blueprint(loyalty_bp)
    app.register_blueprint(coupons_bp)
    app.register_blueprint(campaigns_bp)
    app.register_blueprint(segments_bp)
    app.register_blueprint(growth_bp)
    app.register_blueprint(features_api_bp)
    app.register_blueprint(seo_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(recipes_bp)
    app.register_blueprint(procurement_bp)
    # Phase 3D — Omnichannel, Kitchen Matrix, Delivery, JayaAI, Reconciliation
    app.register_blueprint(omnichannel_bp)
    app.register_blueprint(reconciliation_bp)
    app.register_blueprint(kitchen_matrix_bp)
    app.register_blueprint(delivery_bp)
    app.register_blueprint(jaya_ai_bp)
    # Phase 4 — Enterprise SaaS, Central Kitchen, Multi-Outlet, Workforce, Developer Platform
    app.register_blueprint(enterprise_bp)
    app.register_blueprint(ck_bp)
    app.register_blueprint(saas_bp)
    app.register_blueprint(workforce_bp)
    app.register_blueprint(developer_bp)
    app.register_blueprint(finance_bp)
    # Phase 3D — Aggregator Webhooks
    app.register_blueprint(webhooks_bp)
    # Phase 4 — JayaAI, Voice POS
    app.register_blueprint(ai_bp)
    app.register_blueprint(voice_bp)
    # Phase 4.7 — Offline POS & Hardware Sync
    app.register_blueprint(offline_sync_bp)


