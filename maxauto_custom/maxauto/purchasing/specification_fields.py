# Copyright (c) 2025, Max Auto Cables Pvt Ltd
# License: MIT

"""Specification fields for purchasing child tables.

Adds revision-controlled specification tracking to Material Request Item,
Request for Quotation Item and Purchase Order Item rows:

- custom_material_specification: exact revision used (Link)
- custom_specification_revision: revision snapshot identifier (fetch)
- custom_specification_snapshot: readable technical definition, frozen on
  the row once set (never refreshed from the master afterwards)
- additional requirements stay transaction specific

The row-level values are carried forward across MR -> RFQ -> PO by
ERPNext's standard get_mapped_doc mappers because the fieldnames are
identical on all three child tables.
"""

import frappe
from frappe import _

from maxauto_custom.maxauto.utils.specification import (
	build_specification_snapshot,
	get_current_specification_for_item,
	get_item_specification,
)

SPEC_LINK_FIELD = "custom_material_specification"
REVISION_FIELD = "custom_specification_revision"
SNAPSHOT_FIELD = "custom_specification_snapshot"

SUPPORTED_PARENT_DOCTYPES = ("Material Request", "Request for Quotation", "Purchase Order")


def validate(doc, method=None):
	"""doc_events validate handler for MR / RFQ / PO."""
	if doc.doctype not in SUPPORTED_PARENT_DOCTYPES:
		return

	for row in doc.get("items") or []:
		apply_specification_fields(doc, row)


def apply_specification_fields(doc, row):
	spec_name = row.get(SPEC_LINK_FIELD)

	# Default the row to the Item's current approved revision when unset
	if not spec_name and row.get("item_code"):
		spec_name = default_specification_for_item(row.item_code)
		if spec_name:
			row.set(SPEC_LINK_FIELD, spec_name)

	if not spec_name:
		return

	spec = frappe.db.get_value(
		"Material Specification",
		spec_name,
		["revision", "revision_status"],
		as_dict=True,
	)
	if not spec:
		frappe.throw(
			_("Row {0}: Material Specification {1} does not exist").format(row.idx, spec_name)
		)

	# Historical rows may keep a Superseded revision; only unapproved drafts warn
	if spec.revision_status not in ("Approved", "Superseded"):
		frappe.msgprint(
			_("Row {0}: Material Specification {1} is {2}, not Approved").format(
				row.idx, frappe.bold(spec_name), frappe.bold(spec.revision_status)
			),
			indicator="orange",
			alert=True,
		)

	if not row.get(REVISION_FIELD):
		row.set(REVISION_FIELD, spec.revision)

	if should_refresh_snapshot(doc, row, spec_name):
		row.set(SNAPSHOT_FIELD, build_specification_snapshot(spec_name))


def default_specification_for_item(item_code):
	"""The revision a new purchasing row should start from for this item.

	Prefers the Item master's linked revision when it is still Approved,
	otherwise falls back to the latest Approved revision of the item.
	"""
	linked = get_item_specification(item_code)
	if linked:
		status = frappe.db.get_value("Material Specification", linked, "revision_status")
		if status == "Approved":
			return linked
	return get_current_specification_for_item(item_code)


def should_refresh_snapshot(doc, row, spec_name):
	"""The snapshot is frozen on the row: it is built once and only rebuilt
	when the row's specification link itself changes."""
	if not row.get(SNAPSHOT_FIELD):
		return True

	if doc.is_new() or not row.name:
		# Brand new row: whatever is pre-filled stays
		return False

	stored_spec = frappe.db.get_value(row.doctype, row.name, SPEC_LINK_FIELD)
	return stored_spec != spec_name


@frappe.whitelist()
def get_specification_snapshot(spec_name):
	"""Whitelisted snapshot fetch used by the item-row client scripts."""
	return build_specification_snapshot(spec_name)
