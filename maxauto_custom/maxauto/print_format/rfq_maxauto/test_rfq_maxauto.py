# Copyright (c) 2025, Max Auto Cables Pvt Ltd
# License: MIT

"""Offline render test for the standard "RFQ Maxauto" print format.

Runs without a site: python3 maxauto/print_format/rfq_maxauto/test_rfq_maxauto.py
"""

import os

import jinja2


class D(dict):
    def __getattr__(self, k):
        try:
            return self[k]
        except KeyError:
            raise AttributeError(k)

    @property
    def items(self):
        return self["items"]

    def get(self, k, d=None):
        return dict.get(self, k, d)


u = type(
    "u",
    (),
    {
        "formatdate": staticmethod(lambda d: "2026-10-14"),
        "fmt_money": staticmethod(lambda v, c=None, currency=None: f"{c or currency} {v}"),
    },
)()


class DB:
    def get_value(self, doctype, filters, field=None):
        if doctype == "Dynamic Link" and filters.get("link_type") == "Warehouse":
            return "WH-ADDR-001"
        return ""


class AddrDoc:
    name = "WH-ADDR-001"

    def get_display(self):
        return "Plant Road 7, Pune 411001"


def make_ctx(with_warehouse=False, with_snapshot=True):
    item = D(
        item_code="MAX-ITEM-001",
        item_name="Precision Bracket",
        description="Steel bracket",
        custom_request_specification="M8 bolts, anodized finish",
        custom_material_specification="MS-SS304-045-0003" if with_snapshot else None,
        custom_specification_revision="Rev 02" if with_snapshot else None,
        custom_specification_snapshot=(
            "Material: Stainless Steel SS304 (SS304-045)\nRevision: Rev 02 (Approved)"
            if with_snapshot
            else None
        ),
        qty=10,
        uom="Nos",
        schedule_date="2026-10-25",
    )
    doc = D(
        doctype="Request for Quotation",
        name="PUR-RFQ-2026-0001",
        company="MaxAuto Industries",
        transaction_date="2026-10-14",
        schedule_date="2026-10-25",
        status="Open",
        billing_address_display="12 Works Road, Chennai",
        supplier="MAX-0001",
        message_for_supplier="Please quote your best rates.",
        suppliers=[
            D(supplier="MAX-0001", supplier_name="Zebronics Supplies", email_id="buy@zeb.com"),
            D(supplier="MAX-0002", supplier_name="Other Vendor", email_id="other@vendor.com"),
        ],
        items=[item],
        terms="Delivery within 2 weeks.",
    )
    if with_warehouse:
        doc["custom_warehouse"] = "Plant A - Pune"
    return {
        "_": lambda s: s,
        "frappe": type(
            "f",
            (),
            {"utils": u, "db": DB(), "form_dict": {"supplier": ""}, "get_doc": staticmethod(lambda dt, n: AddrDoc())},
        )(),
        "doc": doc,
    }


def render(html):
    return jinja2.Environment().from_string(html).render(make_ctx())


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    html = open(os.path.join(here, "rfq_maxauto.html")).read()
    out = render(html)

    # header + parties (3-column table)
    assert "PUR-RFQ-2026-0001" in out, "doc name missing"
    assert "Zebronics Supplies" in out and "Other Vendor" not in out, "supplier filter failed"
    assert "Bill To" in out and "Ship To" in out, "3-column party labels missing"
    assert "12 Works Road, Chennai" in out, "bill-to address missing"

    # item extras
    assert "Steel bracket" in out, "item description missing"
    assert "M8 bolts, anodized finish" in out, "additional requirements missing"
    assert "MS-SS304-045-0003" in out and "Rev 02" in out, "spec revision badge missing"
    assert "Revision: Rev 02 (Approved)" in out, "specification snapshot missing"

    # compact layout + app asset logo (no private-files dependency)
    assert "max-width: 160px" in html and "max-height: 45px" in html, "logo not compact"
    assert "/assets/maxauto_custom/images/logo.svg" in out, "asset logo missing"
    assert "/private/files/" not in out, "private file reference leaked"

    # ship-to falls back to billing address when no warehouse is set
    # (address then appears in both Bill To and Ship To columns)
    assert out.count("Ship To") == 1 and out.count("12 Works Road, Chennai") == 2

    # warehouse-linked address drives ship-to when set
    ctx = make_ctx(with_warehouse=True)
    o2 = jinja2.Environment().from_string(html).render(ctx)
    assert "Plant Road 7, Pune 411001" in o2, "ship-to from warehouse address missing"
    assert o2.count("12 Works Road, Chennai") == 1, "bill-to should render exactly once"

    # structure sanity
    assert out.strip().endswith("</html>"), "html not closed"
    assert "<table class=\"ma-parties\">" in out, "3-column parties table missing"

    print("RFQ MAXAUTO RENDER OK -", len(out), "chars")


if __name__ == "__main__":
    main()
