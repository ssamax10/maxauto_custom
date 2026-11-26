# Copyright (c) 2025, Max Auto Cables Pvt Ltd
# License: MIT

"""Product specification fields for production documents.

Adds revision-controlled product specification tracking to the production
documents that consume a Product Specification:

- Stranding Batch (product_specification)
- Closing Batch (product_specification) and its Closing Batch Input rows
  (material_specification - legacy fieldname, links to Product Specification)
- Manufacturing Routing (product_specification)

On each document (and child row) the revision and a readable technical
snapshot of the linked Product Specification revision are frozen once set:
they are never refreshed from the master afterwards, so a batch keeps the
exact approved definition it was produced against even after the
specification is superseded by a newer revision.
"""

import frappe
from frappe import _

from maxauto_custom.maxauto.utils.specification import (
    build_product_specification_snapshot,
)

REVISION_FIELD = "product_specification_revision"
SNAPSHOT_FIELD = "product_specification_snapshot"

# Per-doctype link fieldnames (Closing Batch Input carries a legacy
# fieldname that predates the split between material and product specs).
SPEC_LINK_FIELDS = {
    "Stranding Batch": "product_specification",
    "Closing Batch": "product_specification",
    "Manufacturing Routing": "product_specification",
    "Closing Batch Input": "material_specification",
}

SUPPORTED_PARENT_DOCTYPES = ("Stranding Batch", "Closing Batch", "Manufacturing Routing")


def validate(doc, method=None):
    """doc_events validate handler for the production documents."""
    if doc.doctype not in SUPPORTED_PARENT_DOCTYPES:
        return

    link_field = SPEC_LINK_FIELDS[doc.doctype]
    if doc.get(link_field):
        apply_specification_fields(doc, doc, link_field)

    # Closing Batch input strands carry their own (input) specification
    if doc.doctype == "Closing Batch":
        child_link = SPEC_LINK_FIELDS["Closing Batch Input"]
        for row in doc.get("input_strands") or []:
            if row.get(child_link):
                apply_specification_fields(doc, row, child_link)


def apply_specification_fields(doc, row, link_field):
    spec_name = row.get(link_field)
    if not spec_name:
        return

    spec = frappe.db.get_value(
        "Product Specification",
        spec_name,
        ["revision", "revision_status"],
        as_dict=True,
    )
    if not spec:
        frappe.throw(
            _("{0} {1}: Product Specification {2} does not exist").format(
                row.doctype, row.get("name") or "", frappe.bold(spec_name)
            )
        )

    # Historical rows may keep a Superseded revision; only unapproved drafts warn
    if spec.revision_status not in ("Approved", "Superseded"):
        frappe.msgprint(
            _("Product Specification {0} is {1}, not Approved").format(
                frappe.bold(spec_name), frappe.bold(spec.revision_status)
            ),
            indicator="orange",
            alert=True,
        )

    if not row.get(REVISION_FIELD):
        row.set(REVISION_FIELD, spec.revision)

    if should_refresh_snapshot(doc, row, spec_name, link_field):
        row.set(SNAPSHOT_FIELD, build_product_specification_snapshot(spec_name))


def should_refresh_snapshot(doc, row, spec_name, link_field):
    """The snapshot is frozen on the row: it is built once and only rebuilt
    when the row's specification link itself changes."""
    if not row.get(SNAPSHOT_FIELD):
        return True

    if doc.is_new() or not row.name:
        # Brand new row: whatever is pre-filled stays
        return False

    stored_spec = frappe.db.get_value(row.doctype, row.name, link_field)
    return stored_spec != spec_name


@frappe.whitelist()
def get_product_specification_snapshot(spec_name):
    """Whitelisted snapshot fetch used by the production client scripts."""
    return build_product_specification_snapshot(spec_name)
