# Copyright (c) 2025, Max Auto Cables Pvt Ltd
# License: MIT

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, today

from maxauto_custom.maxauto.utils.specification import (
    build_product_specification_snapshot,
)

# The framework's test-record preloader walks Link fields (approved_by -> User).
# Generating masters fails on a site carrying real data; these tests create
# their own specifications.
IGNORE_TEST_RECORD_DEPENDENCIES = ["Item", "User", "Machine"]


def make_product_specification(**kwargs):
    """Create a Product Specification with a unique product name per test."""
    name = kwargs.pop("product_name", None) or "Test Product {}".format(
        frappe.generate_hash(length=6)
    )
    doc = frappe.get_doc(
        {
            "doctype": "Product Specification",
            "product_name": name,
            "product_type": kwargs.pop("product_type", "Rope"),
            "revision": kwargs.pop("revision", "Rev 00"),
            "revision_status": kwargs.pop("revision_status", "Draft"),
        }
    )
    doc.update(kwargs)
    doc.insert()
    return doc


class TestProductSpecification(FrappeTestCase):
    def test_revision_defaults(self):
        doc = make_product_specification(revision=None, revision_status=None)
        self.assertEqual(doc.revision, "Rev 00")
        self.assertEqual(doc.revision_status, "Draft")
        self.assertEqual(doc.is_active, 0)  # drafts are not active

    def test_unique_revision_per_product(self):
        doc = make_product_specification(revision_status="Approved")
        with self.assertRaises(frappe.ValidationError):
            make_product_specification(product_name=doc.product_name)

    def test_effective_date_validation(self):
        with self.assertRaises(frappe.ValidationError):
            make_product_specification(
                revision_status="Approved",
                effective_from=today(),
                effective_to=add_days(today(), -1),
            )

    def test_supersedes_same_product(self):
        other = make_product_specification(revision_status="Approved")
        with self.assertRaises(frappe.ValidationError):
            make_product_specification(supersedes=other.name)

    def test_approved_specification_is_frozen(self):
        doc = make_product_specification(
            revision_status="Approved", wire_diameter=2.5
        )
        fresh = frappe.get_doc("Product Specification", doc.name)
        fresh.wire_diameter = 3.0
        with self.assertRaises(frappe.ValidationError):
            fresh.save()

    def test_cannot_reopen_superseded_revision(self):
        rev0 = make_product_specification(
            revision_status="Approved", effective_from=today()
        )
        make_product_specification(
            product_name=rev0.product_name,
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
        rev0 = make_product_specification(
            revision_status="Approved", effective_from=today()
        )
        rev1 = make_product_specification(
            product_name=rev0.product_name,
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
        doc = make_product_specification(
            revision_status="Approved",
            wire_diameter=2.5,
            construction_code="6x19",
            effective_from=today(),
        )
        new_name = doc.create_new_revision()
        new_doc = frappe.get_doc("Product Specification", new_name)
        self.assertEqual(new_doc.revision, "Rev 01")
        self.assertEqual(new_doc.revision_status, "Draft")
        self.assertEqual(new_doc.supersedes, doc.name)
        self.assertEqual(new_doc.wire_diameter, 2.5)  # technical data carried over
        self.assertEqual(new_doc.construction_code, "6x19")
        self.assertEqual(new_doc.is_active, 0)

    def test_snapshot_builder(self):
        doc = make_product_specification(
            revision_status="Approved",
            construction_code="6x19",
            wire_diameter=2.5,
            breaking_load=150.5,
        )
        snapshot = build_product_specification_snapshot(doc.name)
        self.assertIn("Rev 00", snapshot)
        self.assertIn("Construction: 6x19", snapshot)
        self.assertIn("Breaking Load: 150.5 kN", snapshot)

    def test_freeze_on_stranding_batch(self):
        spec = make_product_specification(
            revision_status="Approved", wire_diameter=2.5
        )
        batch = frappe.get_doc(
            {
                "doctype": "Stranding Batch",
                "batch_date": today(),
                "product_specification": spec.name,
            }
        )
        batch.insert()

        self.assertEqual(batch.product_specification_revision, "Rev 00")
        self.assertIn("Rev 00", batch.product_specification_snapshot)
        self.assertIn("Wire Diameter: 2.5 mm", batch.product_specification_snapshot)
