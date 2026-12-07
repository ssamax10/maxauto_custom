# Copyright (c) 2025, Max Auto Cables Pvt Ltd
# License: MIT

"""Helpers for Material / Product Specification lookups and snapshot building.

The snapshot is a human-readable technical summary of one specific
specification revision. It is stored on transaction rows so transactions
keep the exact approved definition even after the specification is
superseded by a newer revision.
"""

import frappe
from frappe import _


def get_current_specification_for_item(item_code):
    """Name of the latest Approved revision linked to an item, if any."""
    names = frappe.get_all(
        "Material Specification",
        filters={
            "item": item_code,
            "revision_status": "Approved",
            "is_active": 1,
        },
        order_by="effective_from desc, modified desc",
        limit=1,
        pluck="name",
    )
    return names[0] if names else None


def get_item_specification(item_code):
    """The specification the Item master currently points to (any status)."""
    return frappe.db.get_value("Item", item_code, "custom_material_specification")


def get_specification_fields(spec_name):
    """Fetch the specification fields needed for snapshots / validation."""
    return frappe.db.get_value(
        "Material Specification",
        spec_name,
        [
            "name",
            "material_code",
            "material_name",
            "material_type",
            "grade",
            "standard",
            "density",
            "tensile_strength",
            "yield_strength",
            "diameter_mm",
            "thickness_mm",
            "width_mm",
            "length_mm",
            "tolerance",
            "carbon",
            "manganese",
            "silicon",
            "phosphorus",
            "sulfur",
            "other_elements",
            "mill_certificate_required",
            "test_certificate_required",
            "revision",
            "revision_status",
        ],
        as_dict=True,
    )


def _dimension_line(spec):
    parts = []
    if spec.diameter_mm is not None:
        parts.append(_("Diameter: {0} mm").format(spec.diameter_mm))
    if spec.thickness_mm is not None:
        parts.append(_("Thickness: {0} mm").format(spec.thickness_mm))
    if spec.width_mm is not None:
        parts.append(_("Width: {0} mm").format(spec.width_mm))
    if spec.length_mm is not None:
        parts.append(_("Length: {0} mm").format(spec.length_mm))
    if spec.tolerance:
        parts.append(_("Tolerance: {0}").format(spec.tolerance))
    return " | ".join(parts)


def _mechanical_line(spec):
    parts = []
    if spec.tensile_strength is not None:
        parts.append(_("Tensile Strength: {0} MPa").format(spec.tensile_strength))
    if spec.yield_strength is not None:
        parts.append(_("Yield Strength: {0} MPa").format(spec.yield_strength))
    if spec.density is not None:
        parts.append(_("Density: {0} g/cm3").format(spec.density))
    return " | ".join(parts)


def _composition_line(spec):
    parts = []
    for fieldname, symbol in (
        ("carbon", "C"),
        ("manganese", "Mn"),
        ("silicon", "Si"),
        ("phosphorus", "P"),
        ("sulfur", "S"),
    ):
        value = spec.get(fieldname)
        if value:
            parts.append("{0}: {1}%".format(symbol, value))
    if spec.other_elements:
        parts.append(_("Other: {0}").format(spec.other_elements))
    return " | ".join(parts)


def build_specification_snapshot(spec_name):
    """Readable technical summary of one Material Specification revision."""
    if not spec_name:
        return ""

    spec = get_specification_fields(spec_name)
    if not spec:
        frappe.throw(_("Material Specification {0} does not exist").format(spec_name))

    lines = [
        _("Material: {0} ({1})").format(spec.material_name, spec.material_code),
        _("Revision: {0} ({1})").format(spec.revision or "-", spec.revision_status or "-"),
    ]

    if spec.material_type:
        lines.append(_("Material Type: {0}").format(spec.material_type))
    if spec.grade:
        lines.append(_("Grade: {0}").format(spec.grade))
    if spec.standard:
        lines.append(_("Standard: {0}").format(spec.standard))

    dimension = _dimension_line(spec)
    if dimension:
        lines.append(dimension)

    mechanical = _mechanical_line(spec)
    if mechanical:
        lines.append(mechanical)

    composition = _composition_line(spec)
    if composition:
        lines.append(_("Composition: {0}").format(composition))

    lines.append(
        _("Mill Certificate: {0}").format(
            _("Required") if spec.mill_certificate_required else _("Not required")
        )
    )
    lines.append(
        _("Test Certificate: {0}").format(
            _("Required") if spec.test_certificate_required else _("Not required")
        )
    )

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Product Specification
# ---------------------------------------------------------------------------

def get_current_product_specification_for_product(product_name):
    """Name of the latest Approved Product Specification revision for a product."""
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


def get_product_specification_fields(spec_name):
    """Fetch the product specification fields needed for snapshots."""
    return frappe.db.get_value(
        "Product Specification",
        spec_name,
        [
            "name",
            "product_name",
            "product_type",
            "construction_code",
            "wire_diameter",
            "strand_count",
            "core_type",
            "breaking_load",
            "density",
            "revision",
            "revision_status",
        ],
        as_dict=True,
    )


def build_product_specification_snapshot(spec_name):
    """Readable technical summary of one Product Specification revision."""
    if not spec_name:
        return ""

    spec = get_product_specification_fields(spec_name)
    if not spec:
        frappe.throw(_("Product Specification {0} does not exist").format(spec_name))

    lines = [
        _("Product: {0} ({1})").format(spec.product_name, spec.product_type or "-"),
        _("Revision: {0} ({1})").format(spec.revision or "-", spec.revision_status or "-"),
    ]

    if spec.construction_code:
        lines.append(_("Construction: {0}").format(spec.construction_code))
    if spec.wire_diameter is not None:
        lines.append(_("Wire Diameter: {0} mm").format(spec.wire_diameter))
    if spec.strand_count is not None:
        lines.append(_("Strand Count: {0}").format(spec.strand_count))
    if spec.core_type:
        lines.append(_("Core Type: {0}").format(spec.core_type))
    if spec.breaking_load is not None:
        lines.append(_("Breaking Load: {0} kN").format(spec.breaking_load))
    if spec.density is not None:
        lines.append(_("Density: {0} kg/m").format(spec.density))

    return "\n".join(lines)
