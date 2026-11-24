# Restore the "Maxauto" workspace from the app definition.
#
# Run from the bench root:
#   bench --site test.localhost console < apps/maxauto_custom/scripts/restore_maxauto_workspace.py
#
# v16 workspace migration patches (change_link_type_to_workspace_sidebar etc.)
# can rewrite existing workspace records during migrate; this restores the
# content blocks and card links shipped with the app.

import json
import os

print(
	"current content:",
	(frappe.db.get_value("Workspace", "Maxauto", "content") or "<missing>")[:120],
)

path = os.path.join(
	frappe.get_app_path("maxauto_custom"),
	"maxauto",
	"workspace",
	"maxauto",
	"maxauto.json",
)
with open(path) as f:
	data = json.load(f)

if not frappe.db.exists("Workspace", "Maxauto"):
	doc = frappe.get_doc(data)
	doc.insert(ignore_permissions=True)
	print("created missing workspace record")
else:
	doc = frappe.get_doc("Workspace", "Maxauto")
	doc.content = data["content"]
	# child rows must be appended as rows, not assigned as raw dicts
	doc.set("links", [])
	for link in data["links"]:
		doc.append("links", link)
	doc.title = data["title"]
	doc.label = data["label"]
	doc.icon = data["icon"]
	doc.public = 1
	doc.is_hidden = 0
	doc.sequence_id = data.get("sequence_id") or 21
	doc.parent_page = ""
	doc.save(ignore_permissions=True)
	print("updated workspace record")

frappe.db.commit()
frappe.clear_cache()
frappe.clear_document_cache("Workspace", "Maxauto")

print("restored content:", doc.content[:120])
print("links count:", frappe.db.count("Workspace Link", {"parent": doc.name}))
print("DONE - hard reload /app/maxauto (Ctrl+Shift+R)")
