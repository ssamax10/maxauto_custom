# Copyright (c) 2025, Max Auto Cables Pvt Ltd
# License: MIT

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, today

from maxauto_custom.maxauto.doctype.material_specification.material_specification import (
	MaterialSpecification,
)

# The framework's test-record preloader walks Link fields of Material
# Specification (item -> Item, approved_by -> User). Generating ERPNext test
# masters (Item -> Fiscal Year bootstrap) fails on a site that carries real
# data, and these tests do not need generated masters: they create their own
# specifications and, for the item lookup, use any existing Item.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Item", "User"]


def make_material_specification(**kwargs):
	"""Create a Material Specification with a unique material code per test."""
	code = kwargs.pop("material_code", None) or "TESTSPEC-{}".format(
		frappe.generate_hash(length=6)
	).upper()
	doc = frappe.get_doc(
		{
			"doctype": "Material Specification",
			"material_code": code,
			"material_name": kwargs.pop("material_name", "Test Material"),
			"material_type": kwargs.pop("material_type", "Steel"),
			"revision": kwargs.pop("revision", "Rev 00"),
			"revision_status": kwargs.pop("revision_status", "Draft"),
		}
	)
	doc.update(kwargs)
	doc.insert()
	return doc


class TestMaterialSpecification(FrappeTestCase):
	def test_revision_defaults(self):
		doc = make_material_specification(revision=None, revision_status=None)
		self.assertEqual(doc.revision, "Rev 00")
		self.assertEqual(doc.revision_status, "Draft")
		self.assertEqual(doc.is_active, 0)  # drafts are not active

	def test_unique_revision_per_material_code(self):
		doc = make_material_specification(revision_status="Approved")
		with self.assertRaises(frappe.ValidationError):
			make_material_specification(material_code=doc.material_code)

	def test_effective_date_validation(self):
		with self.assertRaises(frappe.ValidationError):
			make_material_specification(
				revision_status="Approved",
				effective_from=today(),
				effective_to=add_days(today(), -1),
			)

	def test_supersedes_same_family(self):
		other = make_material_specification(revision_status="Approved")
		with self.assertRaises(frappe.ValidationError):
			make_material_specification(supersedes=other.name)

	def test_approved_specification_is_frozen(self):
		doc = make_material_specification(revision_status="Approved")
		fresh = frappe.get_doc("Material Specification", doc.name)
		fresh.grade = "Changed Grade"
		with self.assertRaises(frappe.ValidationError):
			fresh.save()

	def test_cannot_reopen_superseded_revision(self):
		rev0 = make_material_specification(revision_status="Approved", effective_from=today())
		make_material_specification(
			material_code=rev0.material_code,
			revision="Rev 01",
			revision_status="Approved",
			supersedes=rev0.name,
			effective_from=add_days(today(), 1),
		)
		rev0.reload()
		self.assertEqual(rev0.revision_status, "Superseded")
		self.assertEqual(rev0.is_active, 0)
		self.assertEqual(rev0.effective_to, today())

		rev0.revision_status = "Approved"
		with self.assertRaises(frappe.ValidationError):
			rev0.save()

	def test_supersede_cascade(self):
		rev0 = make_material_specification(revision_status="Approved", effective_from=today())
		rev1 = make_material_specification(
			material_code=rev0.material_code,
			revision="Rev 01",
			revision_status="Approved",
			supersedes=rev0.name,
			effective_from=add_days(today(), 1),
		)
		rev0.reload()
		self.assertEqual(rev0.revision_status, "Superseded")
		self.assertEqual(rev0.effective_to, today())
		self.assertEqual(rev1.approved_on, today())
		self.assertEqual(rev1.effective_from, add_days(today(), 1))
		self.assertEqual(rev1.is_active, 1)

	def test_create_new_revision(self):
		doc = make_material_specification(
			revision_status="Approved", grade="SS304", effective_from=today()
		)
		new_name = doc.create_new_revision()
		new_doc = frappe.get_doc("Material Specification", new_name)
		self.assertEqual(new_doc.revision, "Rev 01")
		self.assertEqual(new_doc.revision_status, "Draft")
		self.assertEqual(new_doc.supersedes, doc.name)
		self.assertEqual(new_doc.grade, "SS304")  # technical data carried over
		self.assertEqual(new_doc.is_active, 0)

	def test_get_current_specification_for_item(self):
		item = frappe.get_all("Item", pluck="name", limit=1)
		if not item:
			self.skipTest("No Item records available")
		item_code = item[0]

		old = make_material_specification(
			revision_status="Approved", item=item_code, effective_from=add_days(today(), -30)
		)
		current = make_material_specification(
			material_code=old.material_code,
			revision="Rev 01",
			revision_status="Approved",
			item=item_code,
			effective_from=today(),
		)

		spec_name = MaterialSpecification.get_current_specification_for_item(item_code)
		self.assertEqual(spec_name, current.name)
