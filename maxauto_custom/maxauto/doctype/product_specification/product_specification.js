// Copyright (c) 2025, Max Auto Cables Pvt Ltd
// License: MIT

frappe.ui.form.on("Product Specification", {
    refresh(frm) {
        if (frm.is_new()) {
            return;
        }

        // Each approved revision is a separate document: changes go through a
        // new revision, never by editing an approved one.
        if (["Approved", "Superseded"].includes(frm.doc.revision_status)) {
            frm.add_custom_button(__("Create New Revision"), () => {
                frappe.confirm(
                    __(
                        "Create a new Draft revision superseding {0}? The technical definition will be carried over for editing.",
                        [frm.doc.name]
                    ),
                    () => {
                        frm.call("create_new_revision").then((r) => {
                            if (r.message) {
                                frappe.show_alert({
                                    message: __("New revision {0} created", [r.message]),
                                    indicator: "green",
                                });
                                frappe.set_route("Form", "Product Specification", r.message);
                            }
                        });
                    }
                );
            }, __("Revision"));
        }

        // Show the supersede chain for context
        if (frm.doc.supersedes) {
            frm.add_custom_button(
                __(frm.doc.supersedes),
                () => frappe.set_route("Form", "Product Specification", frm.doc.supersedes),
                __("Supersedes")
            );
        }
    },
});
