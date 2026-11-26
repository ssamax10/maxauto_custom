# Copyright (c) 2025, Max Auto Cables Pvt Ltd
# License: MIT

"""Migrate Product Specification to the revision-control model.

- revision: Rev 00, Rev 01, ... per product_name family in creation order
- revision_status: mapped from the legacy submittable lifecycle
  (docstatus 1 -> Approved, 0 -> Draft, 2 -> Obsolete)
- docstatus: flattened to 0 (the doctype is no longer submittable)
- is_active / approved_on: stamped alongside the mapped status
- backfills the frozen product spec revision + snapshot on existing
  production documents (stranding batches, closing batches + inputs,
  manufacturing routings) that already reference a specification

Idempotent: rows already carrying both revision and status are left
untouched; docstatus is only flattened while nonzero.
"""

import frappe
from frappe.utils import today


def execute():
    specs = frappe.get_all(
        "Product Specification",
        fields=["name", "product_name", "revision", "revision_status", "docstatus"],
        order_by="product_name asc, creation asc",
    )

    family_counter = {}
    updates = 0
    for spec in specs:
        values = {}

        if not spec.revision:
            next_number = family_counter.get(spec.product_name, -1) + 1
            values["revision"] = "Rev {:02d}".format(next_number)
            family_counter[spec.product_name] = next_number

        if not spec.revision_status:
            if spec.docstatus == 1:
                values["revision_status"] = "Approved"
                values["is_active"] = 1
                values["approved_on"] = today()
            elif spec.docstatus == 2:
                values["revision_status"] = "Obsolete"
                values["is_active"] = 0
            else:
                values["revision_status"] = "Draft"
                values["is_active"] = 0

        if spec.docstatus:
            values["docstatus"] = 0

        if values:
            frappe.db.set_value(
                "Product Specification", spec.name, values, update_modified=False
            )
            updates += 1

    if updates:
        frappe.db.commit()

    frozen = backfill_production_snapshots()
    if frozen:
        frappe.db.commit()

    print(
        f"[maxauto_custom] migrated {updates} Product Specification records "
        f"to the revision model; froze snapshots on {frozen} production rows"
    )


def backfill_production_snapshots():
    """Freeze revision + snapshot on existing production documents."""
    from maxauto_custom.maxauto.manufacturing.product_specification_fields import (
        REVISION_FIELD,
        SNAPSHOT_FIELD,
        SPEC_LINK_FIELDS,
    )
    from maxauto_custom.maxauto.utils.specification import (
        build_product_specification_snapshot,
    )

    frozen = 0

    parents = (
        ("Stranding Batch", "product_specification", None),
        ("Closing Batch", "product_specification", "input_strands"),
        ("Manufacturing Routing", "product_specification", None),
    )

    for doctype, link_field, child_tablefield in parents:
        names = frappe.get_all(doctype, {link_field: ("is", "set")}, pluck="name")
        for name in names:
            doc = frappe.get_doc(doctype, name)

            spec_name = doc.get(link_field)
            if spec_name and not doc.get(SNAPSHOT_FIELD):
                revision = frappe.db.get_value("Product Specification", spec_name, "revision")
                doc.db_set(REVISION_FIELD, revision or "", update_modified=False)
                doc.db_set(
                    SNAPSHOT_FIELD, build_product_specification_snapshot(spec_name),
                    update_modified=False,
                )
                frozen += 1

            if child_tablefield:
                child_link = SPEC_LINK_FIELDS["Closing Batch Input"]
                for row in doc.get(child_tablefield) or []:
                    row_spec = row.get(child_link)
                    if row_spec and not row.get(SNAPSHOT_FIELD):
                        row_revision = frappe.db.get_value(
                            "Product Specification", row_spec, "revision"
                        )
                        frappe.db.set_value(
                            "Closing Batch Input",
                            row.name,
                            {
                                REVISION_FIELD: row_revision or "",
                                SNAPSHOT_FIELD: build_product_specification_snapshot(row_spec),
                            },
                            update_modified=False,
                        )
                        frozen += 1

    return frozen
