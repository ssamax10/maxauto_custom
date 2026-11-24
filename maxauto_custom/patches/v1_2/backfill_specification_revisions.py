# Copyright (c) 2025, Max Auto Cables Pvt Ltd
# License: MIT

import re

import frappe


def execute():
	"""Backfill revision identifiers and statuses on existing records.

	- revision: Rev 00, Rev 01, ... per material_code family in creation
	  order, continuing after any revision numbers already present
	- revision_status: Approved when empty (existing specs are in use)

	Idempotent: records that already carry both values are left untouched.
	"""
	specs = frappe.get_all(
		"Material Specification",
		fields=["name", "material_code", "revision", "revision_status"],
		order_by="material_code asc, creation asc",
	)

	family_counter = {}
	for spec in specs:
		if spec.revision:
			match = re.search(r"(\d+)\s*$", spec.revision)
			if match:
				number = int(match.group(1))
				family_counter[spec.material_code] = max(
					family_counter.get(spec.material_code, -1), number
				)

	updates = 0
	for spec in specs:
		values = {}
		if not spec.revision:
			next_number = family_counter.get(spec.material_code, -1) + 1
			values["revision"] = "Rev {:02d}".format(next_number)
			family_counter[spec.material_code] = next_number
		if not spec.revision_status:
			values["revision_status"] = "Approved"
		if values:
			frappe.db.set_value(
				"Material Specification", spec.name, values, update_modified=False
			)
			updates += 1

	if updates:
		frappe.db.commit()

	print(
		f"[maxauto_custom] backfilled revision fields on {updates} "
		"Material Specification records"
	)
