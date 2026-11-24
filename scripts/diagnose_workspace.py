# Diagnose why the Maxauto workspace page renders blank.
#
# Run from the bench root:
#   bench --site test.localhost console < apps/maxauto_custom/scripts/diagnose_workspace.py
#
# The desk content API (frappe.desk.desktop.get_desktop_page) only catches
# DoesNotExistError; a PermissionError from the module allow-list or any
# other build failure surfaces as a blank page in the SPA. This script runs
# the same code WITHOUT the swallowing try/except and prints the real state.

import json

from frappe.desk.desktop import Workspace, get_desktop_page

print("session user:", frappe.session.user)
print("roles:", frappe.get_roles())
print("is workspace manager:", "Workspace Manager" in frappe.get_roles())

doc = frappe.get_doc("Workspace", "Maxauto")
print("workspace:", doc.name, "| module:", doc.module, "| public:", doc.public, "| is_hidden:", doc.is_hidden)
print("content blocks:", len(json.loads(doc.content)) if doc.content else 0)
print("links rows:", len(doc.links))

page = {
	key: doc.get(key)
	for key in (
		"name", "title", "public", "for_user", "parent_page", "content", "module",
		"icon", "indicator_color", "is_hidden", "app", "type", "link_type",
		"link_to", "external_link",
	)
}

try:
	ws = Workspace(page)
	print("Workspace object built OK")
	print("doc module:", ws.doc.module)
	allowed = ws.allowed_modules or []
	print("allowed_modules count:", len(allowed), "| has 'Maxauto':", "Maxauto" in allowed)
except Exception:
	import traceback
	traceback.print_exc()
	print(">>> Workspace init FAILED - see traceback above")

try:
	ws = Workspace(page)
	ws.build_workspace()
	cards = [c.get("label") for c in ws.cards if c.get("type") == "Card Break"]
	print("build_workspace OK - cards:", cards)
	print("total card links:", sum(len(c.get("links") or []) for c in ws.cards))
except Exception:
	import traceback
	traceback.print_exc()
	print(">>> build_workspace FAILED - see traceback above")

try:
	result = get_desktop_page(json.dumps(page, default=str))
	print("get_desktop_page keys:", sorted(result.keys()))
	cards = (result.get("cards") or {}).get("items") or []
	print("cards returned:", len(cards))
	for card in cards:
		print(
			"  card:", card.get("label"),
			"| links:", len(card.get("links") or []),
			"| hidden:", card.get("hidden"),
		)
	shortcuts = (result.get("shortcuts") or {}).get("items") or []
	print("shortcuts returned:", len(shortcuts))
	if not cards:
		print(">>> API returned empty - check the Error Log for 'Workspace Missing'")
except Exception:
	import traceback
	traceback.print_exc()
	print(">>> get_desktop_page RAISED (the SPA would show a blank page)")

print("recent Error Logs mentioning Workspace:")
for log in frappe.get_all(
	"Error Log",
	filters={"method": ("like", "%desktop%")},
	fields=["name", "method", "creation"],
	order_by="creation desc",
	limit=5,
):
	print("  ", log.name, log.method, log.creation)
