# Copyright (c) 2025, Max Auto Cables Pvt Ltd
# License: MIT

"""Custom fields and client scripts for revision-controlled specifications.

All fields use module "Maxauto" so they are captured by the app's fixture
export (bench export-fixtures --app maxauto_custom) and re-created
idempotently on every migrate via the after_migrate hook.
"""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

PURCHASING_CHILD_TABLES = (
    "Material Request Item",
    "Request for Quotation Item",
    "Purchase Order Item",
)

ITEM_FIELDS = [
    {
        "fieldname": "custom_material_specification",
        "fieldtype": "Link",
        "label": "Material Specification",
        "options": "Material Specification",
        "insert_after": "item_group",
        "in_standard_filter": 1,
    },
    {
        "fieldname": "custom_material_spec_revision",
        "fieldtype": "Data",
        "label": "Specification Revision",
        "insert_after": "custom_material_specification",
        "fetch_from": "custom_material_specification.revision",
        "read_only": 1,
    },
]


def _child_table_fields(include_additional_requirements=True):
    fields = [
        {
            "fieldname": "custom_material_specification",
            "fieldtype": "Link",
            "label": "Material Specification",
            "options": "Material Specification",
            "insert_after": "item_name",
            "in_list_view": 1,
        },
        {
            "fieldname": "custom_specification_revision",
            "fieldtype": "Data",
            "label": "Specification Revision",
            "insert_after": "custom_material_specification",
            "fetch_from": "custom_material_specification.revision",
            "read_only": 1,
            "in_list_view": 1,
        },
        {
            "fieldname": "custom_specification_snapshot",
            "fieldtype": "Small Text",
            "label": "Specification Snapshot",
            "insert_after": "custom_specification_revision",
            "read_only": 1,
        },
    ]
    if include_additional_requirements:
        fields.append(
            {
                "fieldname": "custom_additional_requirements",
                "fieldtype": "Small Text",
                "label": "Additional Requirements",
                "insert_after": "custom_specification_snapshot",
            }
        )
    return fields


def _custom_fields_dict():
    custom_fields = {"Item": ITEM_FIELDS}
    for doctype in PURCHASING_CHILD_TABLES:
        # Request for Quotation Item already carries custom_request_specification
        # (relabeled "Additional Requirements" below) - do not create a duplicate.
        include_requirements = doctype != "Request for Quotation Item"
        custom_fields[doctype] = _child_table_fields(include_additional_requirements=include_requirements)
    return custom_fields


_CLIENT_SCRIPT_TEMPLATE = """
frappe.ui.form.on("__PARENT__", {});

frappe.ui.form.on("__CHILD__", {
    item_code(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        if (!row.item_code || row.custom_material_specification) return;
        frappe.db.get_value("Item", row.item_code, "custom_material_specification").then((r) => {
            const spec = r.message && r.message.custom_material_specification;
            if (spec) {
                frappe.model.set_value(cdt, cdn, "custom_material_specification", spec);
            }
        });
    },
    custom_material_specification(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        if (!row.custom_material_specification) {
            frappe.model.set_value(cdt, cdn, "custom_specification_snapshot", "");
            return;
        }
        frappe.call({
            method: "maxauto_custom.maxauto.purchasing.specification_fields.get_specification_snapshot",
            args: { spec_name: row.custom_material_specification },
        }).then((r) => {
            if (r.message !== undefined) {
                frappe.model.set_value(cdt, cdn, "custom_specification_snapshot", r.message);
            }
        });
    },
});
""".strip()

CLIENT_SCRIPTS = {
    "Material Request - Specification Fields": {
        "dt": "Material Request",
        "child_dt": "Material Request Item",
    },
    "Request for Quotation - Specification Fields": {
        "dt": "Request for Quotation",
        "child_dt": "Request for Quotation Item",
    },
    "Purchase Order - Specification Fields": {
        "dt": "Purchase Order",
        "child_dt": "Purchase Order Item",
    },
}


def setup_client_scripts():
    """Create or refresh the item-row client scripts (module Maxauto)."""
    for script_name, config in CLIENT_SCRIPTS.items():
        script = (
            _CLIENT_SCRIPT_TEMPLATE.replace("__PARENT__", config["dt"])
            .replace("__CHILD__", config["child_dt"])
        )
        if frappe.db.exists("Client Script", script_name):
            existing = frappe.get_doc("Client Script", script_name)
            if existing.script != script or not existing.enabled:
                existing.db_set("script", script)
                existing.db_set("enabled", 1)
        else:
            frappe.get_doc(
                {
                    "doctype": "Client Script",
                    "name": script_name,
                    "dt": config["dt"],
                    "enabled": 1,
                    "module": "Maxauto",
                    "script": script,
                }
            ).insert(ignore_permissions=True)


# Client scripts that freeze the product specification snapshot on the
# production documents (the server-side validate hook does the same on
# save; these keep the form in sync while the user works).
_PRODUCT_SPEC_PARENT_TEMPLATE = """
frappe.ui.form.on("__PARENT__", {
    product_specification(frm) {
        if (!frm.doc.product_specification) {
            frm.set_value("product_specification_snapshot", "");
            return;
        }
        frm.call({
            method: "maxauto_custom.maxauto.manufacturing.product_specification_fields.get_product_specification_snapshot",
            args: { spec_name: frm.doc.product_specification },
        }).then((r) => {
            if (r.message !== undefined) {
                frm.set_value("product_specification_snapshot", r.message);
            }
        });
    },
});
""".strip()

_PRODUCT_SPEC_CHILD_TEMPLATE = """

frappe.ui.form.on("Closing Batch Input", {
    material_specification(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        if (!row.material_specification) {
            frappe.model.set_value(cdt, cdn, "product_specification_snapshot", "");
            return;
        }
        frappe.call({
            method: "maxauto_custom.maxauto.manufacturing.product_specification_fields.get_product_specification_snapshot",
            args: { spec_name: row.material_specification },
        }).then((r) => {
            if (r.message !== undefined) {
                frappe.model.set_value(cdt, cdn, "product_specification_snapshot", r.message);
            }
        });
    },
});
""".strip()

PRODUCT_SPEC_CLIENT_SCRIPTS = {
    "Stranding Batch - Product Specification": {
        "dt": "Stranding Batch",
        "with_child": False,
    },
    "Closing Batch - Product Specification": {
        "dt": "Closing Batch",
        "with_child": True,
    },
    "Manufacturing Routing - Product Specification": {
        "dt": "Manufacturing Routing",
        "with_child": False,
    },
}


def setup_product_specification_scripts():
    """Create or refresh the production client scripts (module Maxauto)."""
    for script_name, config in PRODUCT_SPEC_CLIENT_SCRIPTS.items():
        script = _PRODUCT_SPEC_PARENT_TEMPLATE.replace("__PARENT__", config["dt"])
        if config.get("with_child"):
            script = script + "\n\n" + _PRODUCT_SPEC_CHILD_TEMPLATE
        if frappe.db.exists("Client Script", script_name):
            existing = frappe.get_doc("Client Script", script_name)
            if existing.script != script or not existing.enabled:
                existing.db_set("script", script)
                existing.db_set("enabled", 1)
        else:
            frappe.get_doc(
                {
                    "doctype": "Client Script",
                    "name": script_name,
                    "dt": config["dt"],
                    "enabled": 1,
                    "module": "Maxauto",
                    "script": script,
                }
            ).insert(ignore_permissions=True)


def relabel_legacy_fields():
    """Adjust labels of pre-existing fields; guarded so missing fields never fail."""
    renames = (
        (
            {"dt": "Request for Quotation Item", "fieldname": "custom_request_specification"},
            "Additional Requirements",
        ),
        (
            {"dt": "Item", "fieldname": "custom_specification"},
            "Specification Notes (Legacy)",
        ),
    )
    for filters, label in renames:
        if frappe.db.exists("Custom Field", filters):
            frappe.db.set_value("Custom Field", filters, "label", label, update_modified=False)


def set_default_print_format():
    """Point Request for Quotation's default print format at the app-shipped
    standard format, replacing the legacy DB-installed copy if it was default.

    Guarded: never overrides a deliberately chosen different format.
    """
    doctype = "Request for Quotation"
    current = frappe.db.get_value("DocType", doctype, "default_print_format")
    if current and current not in (None, "", "MaxAuto Request for Quotation", "RFQ Maxauto"):
        return
    if current == "RFQ Maxauto":
        return
    frappe.make_property_setter(
        {
            "doctype_or_field": "DocType",
            "doctype": doctype,
            "property": "default_print_format",
            "value": "RFQ Maxauto",
        }
    )


def set_default_letter_head():
    """Point companies without a chosen letter head at the app-shipped
    "Maxauto" letter head; guarded so a deliberately chosen letter head
    is never overridden.
    """
    letter_head = "Maxauto"
    if not frappe.db.exists("Letter Head", letter_head):
        return

    for company in frappe.get_all("Company", pluck="name"):
        if not frappe.db.get_value("Company", company, "default_letter_head"):
            frappe.db.set_value(
                "Company", company, "default_letter_head", letter_head
            )


def setup():
    """after_migrate hook entry point - idempotent."""
    create_custom_fields(_custom_fields_dict(), ignore_validate=True, update=True)
    setup_client_scripts()
    setup_product_specification_scripts()
    relabel_legacy_fields()
    set_default_print_format()
    set_default_letter_head()
    frappe.db.commit()
