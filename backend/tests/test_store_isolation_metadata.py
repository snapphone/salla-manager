"""Store-isolation invariants in SQLAlchemy metadata."""
from app.models import Base


def test_all_store_owned_business_tables_have_store_id() -> None:
    required = {
        "products", "product_variants", "inventory", "inventory_movements",
        "customers", "orders", "order_items", "webhook_events",
    }
    assert required.issubset(Base.metadata.tables)
    for table_name in required:
        assert "store_id" in Base.metadata.tables[table_name].columns


def test_child_records_have_composite_store_foreign_keys() -> None:
    expected = {
        "product_variants": "products",
        "inventory": "product_variants",
        "inventory_movements": "product_variants",
        "orders": "customers",
        "order_items": "orders",
    }
    for table_name, target_table in expected.items():
        table = Base.metadata.tables[table_name]
        matches = [
            constraint for constraint in table.foreign_key_constraints
            if {element.target_fullname.split(".")[0] for element in constraint.elements}
            == {target_table}
        ]
        assert any(
            {element.parent.name for element in constraint.elements}
            >= {"store_id"}
            for constraint in matches
        ), f"{table_name} must enforce same-store ownership to {target_table}"
