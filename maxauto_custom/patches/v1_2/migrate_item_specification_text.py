# Copyright (c) 2025, Max Auto Cables Pvt Ltd
# License: MIT

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from maxauto_custom.custom_fields import _custom_fields_dict

LEGACY_FIELD = "custom_specification"
LINK_FIELD = "custom_material_specification"


def execute():
	"""Migrate the legacy free-text specification on Item to the Link field.

	Matching order:
	1. A Material Specification whose ``item`` already points at the Item
	   (newest Approved one wins)
	2. Exact legacy-text match against material_code (uppercased)
	3. Exact legacy-text match against material_name

	Unmatched Items are reported for manual linking. The legacy field is
	kept untouched (relabeled) so no data is lost. Idempotent.
	"""
	# The Item link field may not exist yet when patches run before the
	# after_migrate hook - provision it (idempotent) before writing.
	item_fields = _custom_fields_dict().get("Item")
	create_custom_fields({"Item": item_fields}, ignore_validate=True, update=True)

	if not frappe.db.exists("Custom Field", {"dt": "Item", "fieldname": LEGACY_FIELD}):
		print("[maxauto_custom] no legacy Item specification field - nothing to migrate")
		return

	items = frappe.get_all(
		"Item",
		filters={LEGACY_FIELD: ("is", "set")},
		fields=["name", LEGACY_FIELD],
	)

	linked = 0
	unmatched = []
	for item in items:
		text = (item.get(LEGACY_FIELD) or "").strip()
		if not text:
			continue
		if frappe.db.get_value("Item", item.name, LINK_FIELD):
			continue
		match = find_matching_specification(item.name, text)
		if match:
			frappe.db.set_value("Item", item.name, LINK_FIELD, match, update_modified=False)
			linked += 1
		else:
			unmatched.append({"item": item.name, "legacy_text": text})

	if unmatched:
		print(
			"[maxauto_custom] Items whose legacy specification text could not be "
			"matched to a Material Specification (link them manually):"
		)
		for entry in unmatched:
			print(f"  - {entry['item']}: {entry['legacy_text'][:80]}")

	frappe.db.commit()
	print(
		f"[maxauto_custom] Item specification migration: {linked} linked, "
		f"{len(unmatched)} unmatched"
	)


def find_matching_specification(item_code, text):
	"""Find the Material Specification a legacy text value maps to."""
	specs = frappe.get_all(
		"Material Specification",
		filters={"item": item_code},
		order_by="effective_from desc, modified desc",
		pluck="name",
	)
	approved = [
		name
		for name in specs
		if frappe.db.get_value("Material Specification", name, "revision_status") == "Approved"
	]
	if approved:
		return approved[0]

	code_match = frappe.get_all(
		"Material Specification",
		filters={"material_code": text.upper()},
		order_by="modified desc",
		limit=1,
		pluck="name",
	)
	if code_match:
		return code_match[0]

	name_match = frappe.get_all(
		"Material Specification",
		filters={"material_name": text},
		order_by="modified desc",
		limit=1,
		pluck="name",
	)
	return name_match[0] if name_match else None
