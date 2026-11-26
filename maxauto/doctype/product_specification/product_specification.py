# Copyright (c) 2025, Max Auto Cables Pvt Ltd
# License: MIT

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, getdate, today


class ProductSpecification(Document):
    """Product Specification - Technical specifications for rope/cable products.

    Tracks:
    - Product properties (type, construction code)
    - Rope/cable properties (wire diameter, strand count, core, breaking load)
    - Revision control (each approved revision is a separate document)
    """

    REVISION_STATUSES = ("Draft", "Pending Approval", "Approved", "Superseded", "Obsolete")
    FROZEN_STATUSES = ("Approved", "Superseded", "Obsolete")

    # Fields that define the approved technical definition. They are immutable
    # once a revision reaches Approved / Superseded / Obsolete - changes must go
    # through a new revision document.
    TECHNICAL_FIELDS = (
        "product_name",
        "product_type",
        "construction_code",
        "wire_diameter",
        "strand_count",
        "core_type",
        "breaking_load",
        "density",
        "specifications_notes",
        "revision",
        "supersedes",
    )

    # Lifecycle fields that may still change after a revision is frozen.
    FROZEN_EXEMPT_FIELDS = (
        "revision_status",
        "effective_to",
        "approved_by",
        "approved_on",
        "is_active",
    )

    def validate(self):
        """Validate product specification"""
        self.validate_physical_properties()
        self.set_revision_defaults()
        self.validate_revision_dates()
        self.validate_supersedes()
        self.validate_unique_revision()
        self.validate_revision_transitions()
        self.enforce_frozen_technical_fields()
        self.handle_approval()

    def validate_physical_properties(self):
        """Physical values must be positive where present"""
        for field in ("wire_diameter", "strand_count", "breaking_load"):
            value = getattr(self, field, None)
            if value and value <= 0:
                frappe.throw(_("{0} must be greater than 0").format(
                    self.meta.get_label(field)
                ))

    def set_revision_defaults(self):
        """Default the revision identifier and status for new documents.

        Each approved revision is a separate Product Specification document,
        so a fresh document always starts as an inactive Draft (Rev 00).
        """
        if self.is_new():
            if not self.revision:
                self.revision = "Rev 00"
            if not self.revision_status:
                self.revision_status = "Draft"
            if self.revision_status != "Approved":
                self.is_active = 0

    def validate_revision_dates(self):
        """Effective To must not fall before Effective From"""
        if (
            self.effective_from
            and self.effective_to
            and getdate(self.effective_to) < getdate(self.effective_from)
        ):
            frappe.throw(
                _("Effective To ({0}) cannot be before Effective From ({1})").format(
                    frappe.bold(self.effective_to), frappe.bold(self.effective_from)
                )
            )

    def validate_supersedes(self):
        """A revision may only supersede an Approved revision of the same product"""
        if not self.supersedes:
            return

        if not self.is_new() and self.supersedes == self.name:
            frappe.throw(_("A specification cannot supersede itself"))

        superseded = frappe.db.get_value(
            "Product Specification",
            self.supersedes,
            ["product_name", "revision_status"],
            as_dict=True,
        )
        if not superseded:
            frappe.throw(_("Superseded Specification {0} does not exist").format(
                frappe.bold(self.supersedes)
            ))

        if superseded.product_name != self.product_name:
            frappe.throw(
                _("Superseded Specification {0} belongs to product {1}, not {2}").format(
                    frappe.bold(self.supersedes),
                    frappe.bold(superseded.product_name),
                    frappe.bold(self.product_name),
                )
            )

        if superseded.revision_status not in ("Approved", "Superseded"):
            frappe.throw(
                _("Only an Approved or Superseded specification can be superseded. {0} is {1}.").format(
                    frappe.bold(self.supersedes), frappe.bold(superseded.revision_status)
                )
            )

    def validate_unique_revision(self):
        """The (product name, revision) combination identifies the exact approved definition"""
        if not (self.product_name and self.revision):
            return

        duplicate = frappe.db.exists(
            "Product Specification",
            {
                "product_name": self.product_name,
                "revision": self.revision,
                "name": ("!=", self.name),
            },
        )
        if duplicate:
            frappe.throw(
                _("Revision {0} already exists for product {1}: {2}").format(
                    frappe.bold(self.revision), frappe.bold(self.product_name), frappe.bold(duplicate)
                )
            )

    def validate_revision_transitions(self):
        """Lifecycle guard - frozen revisions cannot be reopened"""
        old_status = None
        if not self.is_new():
            old_status = frappe.db.get_value(self.doctype, self.name, "revision_status")

        if old_status in ("Superseded", "Obsolete") and self.revision_status in (
            "Draft", "Pending Approval", "Approved"
        ):
            frappe.throw(
                _("Revision {0} of {1} is {2} and cannot be reopened. Create a new revision instead.").format(
                    frappe.bold(self.revision), frappe.bold(self.product_name), frappe.bold(old_status)
                )
            )

        if old_status == "Approved" and self.revision_status in ("Draft", "Pending Approval"):
            frappe.throw(
                _("An Approved revision cannot go back to {0}. Mark it Superseded or Obsolete instead.").format(
                    frappe.bold(self.revision_status)
                )
            )

    def enforce_frozen_technical_fields(self):
        """Block edits to the technical definition of an approved revision"""
        if self.is_new():
            return

        old_status = frappe.db.get_value(self.doctype, self.name, "revision_status")
        if old_status not in self.FROZEN_STATUSES:
            return

        old_doc = frappe.get_doc(self.doctype, self.name)
        for fieldname in self.TECHNICAL_FIELDS:
            if fieldname in self.FROZEN_EXEMPT_FIELDS:
                continue
            if getattr(self, fieldname, None) != old_doc.get(fieldname):
                frappe.throw(
                    _("{0} cannot be changed on revision {1} ({2}). Create a new revision instead.").format(
                        frappe.bold(self.meta.get_label(fieldname)),
                        frappe.bold(self.revision),
                        frappe.bold(old_status),
                    )
                )

    def handle_approval(self):
        """Stamp approval details and activate the revision when it is approved"""
        if self.revision_status != "Approved":
            return

        old_status = None
        if not self.is_new():
            old_status = frappe.db.get_value(self.doctype, self.name, "revision_status")

        if old_status != "Approved":
            if not self.approved_on:
                self.approved_on = today()
            if not self.approved_by:
                self.approved_by = frappe.session.user
            if not self.effective_from:
                self.effective_from = today()

        self.is_active = 1

    def on_update(self):
        """Cascade the supersede chain when a new revision gets approved"""
        self.cascade_supersede()

    def cascade_supersede(self):
        """When this revision is approved and supersedes another approved
        revision, retire the predecessor (Superseded, inactive, effective_to set)."""
        if self.revision_status != "Approved" or not self.supersedes:
            return

        predecessor_status = frappe.db.get_value(
            "Product Specification", self.supersedes, "revision_status"
        )
        if predecessor_status != "Approved":
            return

        effective_to = add_days(self.effective_from, -1) if self.effective_from else today()
        frappe.db.set_value(
            "Product Specification",
            self.supersedes,
            {
                "revision_status": "Superseded",
                "effective_to": effective_to,
                "is_active": 0,
            },
        )

    @frappe.whitelist()
    def create_new_revision(self):
        """Clone this revision into the next Draft revision (supersedes = this doc)"""
        if self.revision_status not in ("Approved", "Superseded"):
            frappe.throw(
                _("Only Approved or Superseded specifications can be superseded by a new revision")
            )

        new_doc = frappe.copy_doc(self)
        new_doc.revision = self.get_next_revision_number()
        new_doc.revision_status = "Draft"
        new_doc.supersedes = self.name
        new_doc.effective_from = None
        new_doc.effective_to = None
        new_doc.approved_by = None
        new_doc.approved_on = None
        new_doc.specification_document = None
        new_doc.change_description = None
        new_doc.is_active = 0
        new_doc.insert()
        return new_doc.name

    def get_next_revision_number(self):
        """Next Rev NN for this product family"""
        existing = frappe.get_all(
            "Product Specification",
            filters={"product_name": self.product_name},
            pluck="revision",
        )
        max_number = 0
        for revision in existing or []:
            match = re.search(r"(\d+)\s*$", revision or "")
            if match:
                max_number = max(max_number, int(match.group(1)))
        return "Rev {:02d}".format(max_number + 1)

    @staticmethod
    def get_specifications_for_product(product_name):
        """Get all active specifications for a product"""
        return frappe.get_all(
            "Product Specification",
            filters={
                "product_name": product_name,
                "is_active": 1
            },
            fields=["name", "product_name", "product_type", "construction_code",
                "revision", "revision_status", "effective_from"],
            order_by="modified desc"
        )

    @staticmethod
    def get_current_specification_for_product(product_name):
        """Get the latest Approved revision for a product, if any"""
        names = frappe.get_all(
            "Product Specification",
            filters={
                "product_name": product_name,
                "revision_status": "Approved",
                "is_active": 1,
            },
            order_by="effective_from desc, modified desc",
            limit=1,
            pluck="name",
        )
        return names[0] if names else None
