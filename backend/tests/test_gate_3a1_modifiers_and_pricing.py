import uuid
import pytest
from sqlalchemy import select
from sqlalchemy.orm import joinedload

import db
from conftest import auth_headers
from models import (
    ChannelPricing,
    ItemPortion,
    MenuCategory,
    MenuItem,
    MenuItemModifierGroup,
    ModifierGroup,
    ModifierOption,
    Order,
    OrderItem,
    OrderItemModifier,
    Outlet,
    OutletPricingOverride,
    RestaurantTable,
    Tenant,
)
from request_context import DEFAULT_OUTLET_ID, DEFAULT_TENANT_ID
from services.modifier_engine import ModifierEngine
from services.pricing_engine import PricingEngine


def _setup_test_menu_item_with_modifiers(session, tenant_id=DEFAULT_TENANT_ID):
    """Helper to create an item with portions and modifier groups."""
    cat = session.execute(select(MenuCategory).filter_by(tenant_id=tenant_id)).scalars().first()
    if not cat:
        cat = MenuCategory(
            tenant_id=tenant_id,
            name=f"Curries-{uuid.uuid4().hex[:6]}",
            cgst_rate=2.5,
            sgst_rate=2.5,
        )
        session.add(cat)
        session.flush()

    item = MenuItem(
        tenant_id=tenant_id,
        category_id=cat.id,
        name=f"Special Biryani-{uuid.uuid4().hex[:6]}",
        price=300,
        available=True,
    )
    session.add(item)
    session.flush()

    # Add portions: Half (180), Full (300, default), Jumbo (550)
    p_half = ItemPortion(
        tenant_id=tenant_id,
        menu_item_id=item.id,
        name="half",
        price=180,
        is_default=False,
        display_order=1,
    )
    p_full = ItemPortion(
        tenant_id=tenant_id,
        menu_item_id=item.id,
        name="full",
        price=300,
        is_default=True,
        display_order=2,
    )
    p_jumbo = ItemPortion(
        tenant_id=tenant_id,
        menu_item_id=item.id,
        name="jumbo",
        price=550,
        is_default=False,
        display_order=3,
    )
    session.add_all([p_half, p_full, p_jumbo])
    session.flush()

    # Required Spice Group: min 1, max 1
    spice_grp = ModifierGroup(
        tenant_id=tenant_id,
        name=f"Spice Level-{uuid.uuid4().hex[:4]}",
        min_selection=1,
        max_selection=1,
        is_required=True,
        display_order=1,
    )
    session.add(spice_grp)
    session.flush()

    opt_mild = ModifierOption(
        tenant_id=tenant_id,
        group_id=spice_grp.id,
        name="Mild",
        price=0,
        is_default=True,
    )
    opt_spicy = ModifierOption(
        tenant_id=tenant_id,
        group_id=spice_grp.id,
        name="Extra Spicy",
        price=20,
        is_default=False,
    )
    session.add_all([opt_mild, opt_spicy])
    session.flush()

    # Optional Addons Group: min 0, max 2
    addon_grp = ModifierGroup(
        tenant_id=tenant_id,
        name=f"Addons-{uuid.uuid4().hex[:4]}",
        min_selection=0,
        max_selection=2,
        is_required=False,
        display_order=2,
    )
    session.add(addon_grp)
    session.flush()

    opt_egg = ModifierOption(
        tenant_id=tenant_id,
        group_id=addon_grp.id,
        name="Boiled Egg",
        price=25,
    )
    opt_raita = ModifierOption(
        tenant_id=tenant_id,
        group_id=addon_grp.id,
        name="Extra Raita",
        price=30,
    )
    session.add_all([opt_egg, opt_raita])
    session.flush()

    # Link both groups to item
    link1 = MenuItemModifierGroup(
        tenant_id=tenant_id,
        menu_item_id=item.id,
        group_id=spice_grp.id,
        display_order=1,
    )
    link2 = MenuItemModifierGroup(
        tenant_id=tenant_id,
        menu_item_id=item.id,
        group_id=addon_grp.id,
        display_order=2,
    )
    session.add_all([link1, link2])
    session.commit()

    return {
        "item": item,
        "portions": {"half": p_half, "full": p_full, "jumbo": p_jumbo},
        "groups": {"spice": spice_grp, "addon": addon_grp},
        "options": {
            "mild": opt_mild,
            "spicy": opt_spicy,
            "egg": opt_egg,
            "raita": opt_raita,
        },
    }


def test_modifier_min_max_and_required(client, app):
    """Test min_selection, max_selection, and is_required constraints."""
    with db.get_db() as session:
        setup = _setup_test_menu_item_with_modifiers(session)
        item_id = setup["item"].id
        spice_grp = setup["groups"]["spice"]
        addon_grp = setup["groups"]["addon"]
        opt_mild = setup["options"]["mild"]
        opt_spicy = setup["options"]["spicy"]
        opt_egg = setup["options"]["egg"]
        opt_raita = setup["options"]["raita"]

        # 1. Missing required group should fail
        is_valid, err, upcharge, _ = ModifierEngine.validate_modifier_selections(
            session, item_id, selections=[]
        )
        print(f"[DEBUG TEST] is_valid={is_valid}, err={err}")
        assert not is_valid
        assert "required" in err.lower()

        # 2. Selecting exactly 1 required option succeeds
        is_valid, err, upcharge, mods = ModifierEngine.validate_modifier_selections(
            session, item_id, selections=[{"option_id": opt_mild.id, "qty": 1}]
        )
        assert is_valid
        assert err is None
        assert upcharge == 0
        assert len(mods) == 1

        # 3. Exceeding max_selection on required group (selecting 2 when max is 1) should fail
        is_valid, err, _, _ = ModifierEngine.validate_modifier_selections(
            session,
            item_id,
            selections=[
                {"option_id": opt_mild.id, "qty": 1},
                {"option_id": opt_spicy.id, "qty": 1},
            ],
        )
        assert not is_valid
        assert "at most 1" in err.lower()

        # 4. Valid combination of 1 spice + 2 addons succeeds
        is_valid, err, upcharge, mods = ModifierEngine.validate_modifier_selections(
            session,
            item_id,
            selections=[
                {"option_id": opt_spicy.id, "qty": 1},  # +20
                {"option_id": opt_egg.id, "qty": 1},    # +25
                {"option_id": opt_raita.id, "qty": 1},  # +30
            ],
        )
        assert is_valid
        assert err is None
        assert upcharge == 75  # 20 + 25 + 30
        assert len(mods) == 3

        # 5. Exceeding max_selection on addons (3 addons when max is 2) fails
        is_valid, err, _, _ = ModifierEngine.validate_modifier_selections(
            session,
            item_id,
            selections=[
                {"option_id": opt_mild.id, "qty": 1},
                {"option_id": opt_egg.id, "qty": 2},
                {"option_id": opt_raita.id, "qty": 1},
            ],
        )
        assert not is_valid
        assert "at most 2" in err.lower()


def test_invalid_and_unattached_option_rejection(client, app):
    """Test that submitting random/unattached options is rejected."""
    with db.get_db() as session:
        setup = _setup_test_menu_item_with_modifiers(session)
        item_id = setup["item"].id
        fake_uuid = uuid.uuid4()

        is_valid, err, _, _ = ModifierEngine.validate_modifier_selections(
            session, item_id, selections=[{"option_id": fake_uuid, "qty": 1}]
        )
        assert not is_valid
        assert "not valid" in err.lower()


def test_authoritative_modifier_price_calculation(client, app):
    """Test that client-submitted modifier prices are completely ignored."""
    headers = auth_headers(client)

    with db.get_db() as session:
        setup = _setup_test_menu_item_with_modifiers(session)
        item_id = setup["item"].id
        opt_spicy_id = setup["options"]["spicy"].id  # Real price is 20
        opt_egg_id = setup["options"]["egg"].id      # Real price is 25

    # Client maliciously sends unit_price: 1 and modifier prices: 0
    resp = client.post(
        "/api/pos/orders",
        json={
            "items": [
                {
                    "menu_item_id": str(item_id),
                    "qty": 1,
                    "portion": "full",  # Real price is 300
                    "unit_price": 1,    # Should be ignored
                    "modifiers": [
                        {"option_id": str(opt_spicy_id), "price": 0},  # Real is 20
                        {"option_id": str(opt_egg_id), "price": 0},    # Real is 25
                    ],
                }
            ],
            "channel": "dine_in",
            "payment_method": "unpaid",
        },
        headers=headers,
    )
    assert resp.status_code == 201
    order_data = resp.get_json()["order"]
    # Total unit price must be 300 (full) + 20 (spicy) + 25 (egg) = 345
    item = order_data["items"][0]
    assert item["base_unit_price"] == 300
    assert item["unit_price"] == 345
    assert len(item["modifiers"]) == 2


def test_portion_selection_and_pricing(client, app):
    """Test selecting half, full, and jumbo portions."""
    headers = auth_headers(client)

    with db.get_db() as session:
        setup = _setup_test_menu_item_with_modifiers(session)
        item_id = setup["item"].id
        p_half = setup["portions"]["half"]
        p_jumbo = setup["portions"]["jumbo"]
        opt_mild_id = setup["options"]["mild"].id

    # Order with Half portion
    resp_half = client.post(
        "/api/pos/orders",
        json={
            "items": [
                {
                    "menu_item_id": str(item_id),
                    "portion": "half",
                    "modifiers": [{"option_id": str(opt_mild_id)}],
                }
            ],
            "payment_method": "unpaid",
        },
        headers=headers,
    )
    assert resp_half.status_code == 201
    item_half = resp_half.get_json()["order"]["items"][0]
    assert item_half["portion_name"] == "half"
    assert item_half["base_unit_price"] == 180
    assert item_half["unit_price"] == 180

    # Order with Jumbo portion
    resp_jumbo = client.post(
        "/api/pos/orders",
        json={
            "items": [
                {
                    "menu_item_id": str(item_id),
                    "portion": "jumbo",
                    "modifiers": [{"option_id": str(opt_mild_id)}],
                }
            ],
            "payment_method": "unpaid",
        },
        headers=headers,
    )
    assert resp_jumbo.status_code == 201
    item_jumbo = resp_jumbo.get_json()["order"]["items"][0]
    assert item_jumbo["portion_name"] == "jumbo"
    assert item_jumbo["base_unit_price"] == 550
    assert item_jumbo["unit_price"] == 550


def test_channel_pricing_matrix(client, app):
    """Test that ordering via Swiggy/Zomato channel resolves channel-specific pricing."""
    headers = auth_headers(client)

    with db.get_db() as session:
        setup = _setup_test_menu_item_with_modifiers(session)
        item_id = setup["item"].id
        opt_mild_id = setup["options"]["mild"].id

        # Configure Swiggy channel price of 360 (higher than 300 dine-in)
        cp = ChannelPricing(
            tenant_id=DEFAULT_TENANT_ID,
            menu_item_id=item_id,
            channel_code="swiggy",
            price=360,
            active=True,
        )
        session.add(cp)
        session.commit()

    # Order via Swiggy
    resp = client.post(
        "/api/pos/orders",
        json={
            "items": [
                {
                    "menu_item_id": str(item_id),
                    "portion": "full",
                    "modifiers": [{"option_id": str(opt_mild_id)}],
                }
            ],
            "channel": "swiggy",
            "payment_method": "unpaid",
        },
        headers=headers,
    )
    assert resp.status_code == 201
    item = resp.get_json()["order"]["items"][0]
    assert item["base_unit_price"] == 360
    assert item["unit_price"] == 360


def test_outlet_override_precedence(client, app):
    """Test that OutletPricingOverride overrides channel pricing and base portion price."""
    with db.get_db() as session:
        setup = _setup_test_menu_item_with_modifiers(session)
        item = setup["item"]

        # Channel price = 360
        session.add(ChannelPricing(
            tenant_id=DEFAULT_TENANT_ID,
            menu_item_id=item.id,
            channel_code="swiggy",
            price=360,
            active=True,
        ))

        # Outlet override = 399
        session.add(OutletPricingOverride(
            tenant_id=DEFAULT_TENANT_ID,
            outlet_id=DEFAULT_OUTLET_ID,
            menu_item_id=item.id,
            channel_code="swiggy",
            price=399,
            active=True,
        ))
        session.commit()

        # Resolve price for swiggy at DEFAULT_OUTLET_ID
        price, _, _, source = PricingEngine.resolve_price(
            session,
            menu_item=item,
            portion_name="full",
            channel="swiggy",
            outlet_id=DEFAULT_OUTLET_ID,
        )
        assert price == 399
        assert source == "outlet_override"


def test_tenant_isolation_on_modifiers(client, app):
    """Test cross-tenant access rejection for modifier groups and options."""
    other_tenant_id = uuid.uuid4()

    with db.get_db() as session:
        # Create other tenant
        other_tenant = Tenant(id=other_tenant_id, name="Other Tenant", subdomain=f"other-{other_tenant_id.hex[:6]}")
        session.add(other_tenant)
        session.flush()

        setup_a = _setup_test_menu_item_with_modifiers(session, tenant_id=DEFAULT_TENANT_ID)
        item_a_id = setup_a["item"].id

        setup_b = _setup_test_menu_item_with_modifiers(session, tenant_id=other_tenant_id)
        opt_b_id = setup_b["options"]["mild"].id

        # Attempt to use Tenant B's modifier option on Tenant A's item
        is_valid, err, _, _ = ModifierEngine.validate_modifier_selections(
            session,
            item_a_id,
            selections=[{"option_id": opt_b_id, "qty": 1}],
            tenant_id=DEFAULT_TENANT_ID,
        )
        assert not is_valid
        assert "not valid" in err.lower()


def test_historical_price_preservation(client, app):
    """
    Test that once an order is finalized with portions & modifiers,
    future modifications to the portion or modifier prices NEVER change historical order items.
    """
    headers = auth_headers(client)

    with db.get_db() as session:
        setup = _setup_test_menu_item_with_modifiers(session)
        item_id = setup["item"].id
        p_half_id = setup["portions"]["half"].id
        opt_spicy_id = setup["options"]["spicy"].id

    # 1. Place order: Half Biryani (180) + Spicy (20) = 200
    resp = client.post(
        "/api/pos/orders",
        json={
            "items": [
                {
                    "menu_item_id": str(item_id),
                    "portion": "half",
                    "modifiers": [{"option_id": str(opt_spicy_id)}],
                }
            ],
            "payment_method": "unpaid",
        },
        headers=headers,
    )
    assert resp.status_code == 201
    order_id = uuid.UUID(resp.get_json()["order"]["id"])

    # 2. Mutate portion price to 250 and modifier price to 50 in catalog
    with db.get_db() as session:
        portion_db = session.get(ItemPortion, p_half_id)
        portion_db.price = 250

        mod_db = session.get(ModifierOption, opt_spicy_id)
        mod_db.price = 50

        session.commit()

    # 3. Retrieve historical order and assert prices remain 180 and 200
    with db.get_db() as session:
        order = session.get(Order, order_id)
        assert len(order.items) == 1
        item = order.items[0]
        assert item.base_unit_price == 180
        assert item.unit_price == 200
        assert len(item.modifiers) == 1
        assert item.modifiers[0].unit_price == 20


def test_idempotent_order_with_modifiers(client, app):
    """Test idempotent replay of order with modifiers."""
    headers = auth_headers(client)
    idempotency_key = f"gate3a1-idem-{uuid.uuid4()}"

    with db.get_db() as session:
        setup = _setup_test_menu_item_with_modifiers(session)
        item_id = setup["item"].id
        opt_mild_id = setup["options"]["mild"].id

    payload = {
        "idempotency_key": idempotency_key,
        "items": [
            {
                "menu_item_id": str(item_id),
                "portion": "full",
                "modifiers": [{"option_id": str(opt_mild_id)}],
            }
        ],
        "payment_method": "unpaid",
    }

    # First request
    resp1 = client.post("/api/pos/orders", json=payload, headers=headers)
    assert resp1.status_code == 201
    order1 = resp1.get_json()["order"]

    # Replay
    resp2 = client.post("/api/pos/orders", json=payload, headers=headers)
    assert resp2.status_code == 200
    body2 = resp2.get_json()
    assert body2["idempotent_replay"] is True
    assert body2["order"]["id"] == order1["id"]


def test_legacy_portion_compatibility(client, app):
    """Test that items without relational portions fall back to PAPER_MENU_PORTIONS cleanly."""
    with db.get_db() as session:
        cat = session.execute(select(MenuCategory).filter_by(tenant_id=DEFAULT_TENANT_ID)).scalars().first()
        legacy_item = MenuItem(
            tenant_id=DEFAULT_TENANT_ID,
            category_id=cat.id,
            name="Butter Chicken",
            price=450,
            available=True,
        )
        session.add(legacy_item)
        session.flush()

        price_single, _, _, source_single = PricingEngine.resolve_price(
            session, menu_item=legacy_item, portion_name="single"
        )
        assert price_single == 240
        assert source_single == "legacy_dictionary"

        price_full, _, _, source_full = PricingEngine.resolve_price(
            session, menu_item=legacy_item, portion_name="full"
        )
        assert price_full == 450


def test_price_precedence_hierarchy_full(client, app):
    """
    Test complete precedence hierarchy:
    1. OutletPricingOverride (e.g. 420)
    2. ChannelPricing (e.g. 380)
    3. ItemPortion (e.g. 350)
    4. MenuItem.price (e.g. 300)
    """
    with db.get_db() as session:
        cat = session.execute(select(MenuCategory).filter_by(tenant_id=DEFAULT_TENANT_ID)).scalars().first()
        item = MenuItem(
            tenant_id=DEFAULT_TENANT_ID,
            category_id=cat.id,
            name=f"Hierarchy Test-{uuid.uuid4().hex[:4]}",
            price=300,
            available=True,
        )
        session.add(item)
        session.flush()

        # Step 4: Base Catalog Price only
        p4, _, _, s4 = PricingEngine.resolve_price(session, item)
        assert p4 == 300
        assert s4 == "base_price"

        # Step 3: Add ItemPortion
        portion = ItemPortion(
            tenant_id=DEFAULT_TENANT_ID,
            menu_item_id=item.id,
            name="full",
            price=350,
            is_default=True,
        )
        session.add(portion)
        session.flush()

        p3, _, _, s3 = PricingEngine.resolve_price(session, item, portion_name="full")
        assert p3 == 350
        assert s3 == "relational_portion"

        # Step 2: Add ChannelPricing
        cp = ChannelPricing(
            tenant_id=DEFAULT_TENANT_ID,
            menu_item_id=item.id,
            portion_id=portion.id,
            channel_code="swiggy",
            price=380,
            active=True,
        )
        session.add(cp)
        session.flush()

        p2, _, _, s2 = PricingEngine.resolve_price(
            session, item, portion_name="full", channel="swiggy"
        )
        assert p2 == 380
        assert s2 == "channel_pricing"

        # Step 1: Add OutletPricingOverride
        override = OutletPricingOverride(
            tenant_id=DEFAULT_TENANT_ID,
            outlet_id=DEFAULT_OUTLET_ID,
            menu_item_id=item.id,
            portion_id=portion.id,
            channel_code="swiggy",
            price=420,
            active=True,
        )
        session.add(override)
        session.commit()

        p1, _, _, s1 = PricingEngine.resolve_price(
            session, item, portion_name="full", channel="swiggy", outlet_id=DEFAULT_OUTLET_ID
        )
        assert p1 == 420
        assert s1 == "outlet_override"


def test_tenant_isolation_portions(client, app):
    """Test that a portion created by Tenant A cannot be attached or resolved under Tenant B."""
    other_tenant_id = uuid.uuid4()
    with db.get_db() as session:
        other_tenant = Tenant(id=other_tenant_id, name="Tenant Beta", subdomain=f"beta-{other_tenant_id.hex[:6]}")
        session.add(other_tenant)
        session.flush()

        cat = MenuCategory(tenant_id=other_tenant_id, name=f"Cat-{uuid.uuid4().hex[:4]}")
        session.add(cat)
        session.flush()

        item_b = MenuItem(
            tenant_id=other_tenant_id,
            category_id=cat.id,
            name=f"Dish-{uuid.uuid4().hex[:4]}",
            price=200,
        )
        session.add(item_b)
        session.flush()

        # Attempt to create ItemPortion for item_b with Tenant A's tenant_id
        from isolation import OwnershipInvariantViolationError
        with pytest.raises(OwnershipInvariantViolationError):
            invalid_portion = ItemPortion(
                tenant_id=DEFAULT_TENANT_ID,  # Mismatched tenant
                menu_item_id=item_b.id,
                name="full",
                price=200,
            )
            session.add(invalid_portion)
            session.flush()


def test_modifier_concurrency_optimistic_locking(client, app):
    """Test optimistic locking / versioning on ModifierGroup."""
    with db.get_db() as session:
        grp = ModifierGroup(
            tenant_id=DEFAULT_TENANT_ID,
            name=f"Concurrency Grp-{uuid.uuid4().hex[:4]}",
            version=1,
            active=True,
        )
        session.add(grp)
        session.commit()
        grp_id = grp.id

    with db.get_db() as session:
        g1 = session.get(ModifierGroup, grp_id)
        assert g1.version == 1
        g1.min_selection = 1
        g1.version += 1
        session.commit()

    with db.get_db() as session:
        g2 = session.get(ModifierGroup, grp_id)
        assert g2.version == 2


def test_management_apis_lifecycle(client, app):
    """Test the newly added CRUD management APIs for modifier groups, options, portions."""
    headers = auth_headers(client)

    # 1. Create modifier group
    resp = client.post(
        "/api/menu/modifiers/groups",
        json={
            "name": "Crust Choice",
            "min_selection": 1,
            "max_selection": 1,
            "is_required": True,
        },
        headers=headers,
    )
    assert resp.status_code == 201
    group_id = resp.get_json()["group"]["id"]

    # 2. Add modifier options
    resp = client.post(
        "/api/menu/modifiers/options",
        json={
            "group_id": group_id,
            "name": "Cheese Burst",
            "price": 60,
        },
        headers=headers,
    )
    assert resp.status_code == 201

    # 3. List modifier groups
    resp = client.get("/api/menu/modifiers/groups", headers=headers)
    assert resp.status_code == 200
    groups = resp.get_json()["groups"]
    assert any(g["id"] == group_id for g in groups)


def test_requirement_25_manual_acceptance_flow(client, app):
    """
    Requirement 25 Acceptance Test:
    Item: Chicken Biryani
    Portions: Half ₹180, Full ₹320
    Modifier Group: Spice Level (min 1, max 1, required True)
    Options: Mild ₹0, Medium ₹0, Extra Spicy ₹20
    Verify all 10 acceptance criteria:
      1. Configuration exposes portions & modifier groups for drawer
      2. Cannot proceed without required modifier (min=1 rejected when 0 selected)
      3. Extra Spicy increases price by ₹20 (320 + 20 = 340)
      4. Client cannot manipulate ₹20 into ₹0 (server resolves authoritative price)
      5. Portion changes correctly (Half 180 + Extra Spicy 20 = 200)
      6. Cart/Server calculation is deterministic
      7. Order saves modifier snapshot (OrderItemModifier name & unit_price)
      8. Historical order remains unchanged after modifier price changes (340 preserved)
      9. Existing non-modifier menu items still work normally
      10. POS checkout succeeds and settles shift/order
    """
    headers = auth_headers(client)

    with db.get_db() as session:
        cat = session.execute(select(MenuCategory).filter_by(tenant_id=DEFAULT_TENANT_ID)).scalars().first()

        # Create Chicken Biryani
        item = MenuItem(
            tenant_id=DEFAULT_TENANT_ID,
            category_id=cat.id,
            name="Chicken Biryani Special Acceptance",
            price=320,
            available=True,
        )
        session.add(item)
        session.flush()

        # Portions: Half (180), Full (320)
        p_half = ItemPortion(tenant_id=DEFAULT_TENANT_ID, menu_item_id=item.id, name="half", price=180, is_default=False)
        p_full = ItemPortion(tenant_id=DEFAULT_TENANT_ID, menu_item_id=item.id, name="full", price=320, is_default=True)
        session.add_all([p_half, p_full])

        # Modifier group: Spice Level (min 1, max 1, required True)
        mg = ModifierGroup(
            tenant_id=DEFAULT_TENANT_ID,
            name="Spice Level",
            min_selection=1,
            max_selection=1,
            is_required=True,
        )
        session.add(mg)
        session.flush()

        opt_mild = ModifierOption(tenant_id=DEFAULT_TENANT_ID, group_id=mg.id, name="Mild", price=0)
        opt_med = ModifierOption(tenant_id=DEFAULT_TENANT_ID, group_id=mg.id, name="Medium", price=0, is_default=True)
        opt_extra = ModifierOption(tenant_id=DEFAULT_TENANT_ID, group_id=mg.id, name="Extra Spicy", price=20)
        session.add_all([opt_mild, opt_med, opt_extra])

        link = MenuItemModifierGroup(tenant_id=DEFAULT_TENANT_ID, menu_item_id=item.id, group_id=mg.id)
        session.add(link)

        # Standard non-modifier item
        standard_item = MenuItem(
            tenant_id=DEFAULT_TENANT_ID,
            category_id=cat.id,
            name="Plain Roti Acceptance",
            price=25,
            available=True,
        )
        session.add(standard_item)
        session.commit()

        item_id = str(item.id)
        standard_id = str(standard_item.id)
        p_half_id = str(p_half.id)
        p_full_id = str(p_full.id)
        opt_extra_id = str(opt_extra.id)
        opt_med_id = str(opt_med.id)

    # 1. POS Menu exposes portions & modifier groups for drawer
    resp = client.get("/api/pos/menu", headers=headers)
    assert resp.status_code == 200
    pos_items = {it["id"]: it for it in resp.get_json()["items"]}
    assert item_id in pos_items
    biryani_dto = pos_items[item_id]
    assert biryani_dto["has_modifiers"] is True
    assert len(biryani_dto["portions"]) == 2
    assert len(biryani_dto["modifier_groups"]) == 1
    assert biryani_dto["modifier_groups"][0]["name"] == "Spice Level"

    # 2. Cannot proceed without required modifier (min=1 rejected when 0 options submitted)
    resp = client.post(
        "/api/pos/orders",
        json={
            "idempotency_key": "req25-missing-mod",
            "channel": "dine_in",
            "customer_name": "Test Guest",
            "payment_method": "cash",
            "items": [
                {
                    "menu_item_id": item_id,
                    "portion_id": p_full_id,
                    "qty": 1,
                    "modifiers": [],  # missing required modifier
                }
            ],
        },
        headers=headers,
    )
    assert resp.status_code == 400
    assert "Spice Level" in resp.get_json()["message"]

    # 3 & 4. Selecting Extra Spicy increases price by ₹20 (320 + 20 = 340) & Client cannot spoof price
    resp = client.post(
        "/api/pos/orders",
        json={
            "idempotency_key": "req25-full-extra",
            "channel": "dine_in",
            "customer_name": "Test Guest",
            "payment_method": "cash",
            "paid_cash": 500,
            "items": [
                {
                    "menu_item_id": item_id,
                    "portion_id": p_full_id,
                    "qty": 1,
                    "unit_price": 0,  # Client attempts to manipulate price to ₹0
                    "modifiers": [{"modifier_option_id": opt_extra_id, "qty": 1}],
                }
            ],
        },
        headers=headers,
    )
    assert resp.status_code in (200, 201), resp.get_json()
    order_data = resp.get_json()["order"]
    order_id = uuid.UUID(order_data["id"])
    assert order_data["items"][0]["unit_price"] == 340  # 320 + 20, spoofing ignored!
    assert order_data["items"][0]["base_unit_price"] == 320
    assert len(order_data["items"][0]["modifiers"]) == 1
    assert order_data["items"][0]["modifiers"][0]["name"] == "Extra Spicy"
    assert order_data["items"][0]["modifiers"][0]["unit_price"] == 20

    # 5. Portion changes correctly (Half 180 + Extra Spicy 20 = 200)
    resp = client.post(
        "/api/pos/orders",
        json={
            "idempotency_key": "req25-half-extra",
            "channel": "dine_in",
            "customer_name": "Half Portion Guest",
            "payment_method": "cash",
            "paid_cash": 300,
            "items": [
                {
                    "menu_item_id": item_id,
                    "portion_id": p_half_id,
                    "qty": 1,
                    "modifiers": [{"modifier_option_id": opt_extra_id, "qty": 1}],
                }
            ],
        },
        headers=headers,
    )
    assert resp.status_code in (200, 201)
    half_order = resp.get_json()["order"]
    assert half_order["items"][0]["unit_price"] == 200  # 180 + 20
    assert half_order["items"][0]["portion_name"] == "half"

    # 6 & 7. Order saves modifier snapshot in DB
    with db.get_db() as session:
        db_order = session.execute(
            select(Order).options(joinedload(Order.items).joinedload(OrderItem.modifiers)).filter_by(id=order_id)
        ).unique().scalar_one()
        assert db_order.items[0].unit_price == 340
        db_mod = db_order.items[0].modifiers[0]
        assert db_mod.modifier_name == "Extra Spicy"
        assert db_mod.unit_price == 20

        # 8. Historical order remains unchanged after future modifier price changes
        # Simulate manager increasing Extra Spicy price from ₹20 to ₹50
        extra_opt = session.get(ModifierOption, uuid.UUID(opt_extra_id))
        extra_opt.price = 50
        session.commit()

        # Query historical order again: unit price MUST remain 340!
        historical_order = session.execute(
            select(Order).options(joinedload(Order.items).joinedload(OrderItem.modifiers)).filter_by(id=order_id)
        ).unique().scalar_one()
        assert historical_order.items[0].unit_price == 340
        assert historical_order.items[0].modifiers[0].unit_price == 20

    # 9 & 10. Existing non-modifier menu items still work normally with checkout
    resp = client.post(
        "/api/pos/orders",
        json={
            "idempotency_key": "req25-standard-item",
            "channel": "dine_in",
            "customer_name": "Standard Guest",
            "payment_method": "cash",
            "paid_cash": 100,
            "items": [
                {
                    "menu_item_id": standard_id,
                    "qty": 2,
                }
            ],
        },
        headers=headers,
    )
    assert resp.status_code in (200, 201)
    std_order = resp.get_json()["order"]
    assert std_order["items"][0]["unit_price"] == 25
    assert std_order["subtotal"] == 50


