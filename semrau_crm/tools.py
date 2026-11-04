"""Einmaliger Abgleich bestehender ERPNext-Kunden mit CRM-Organisationen.

Probelauf (ändert nichts):
    bench --site <site> execute semrau_crm.tools.link_existing_customers --kwargs "{'dry_run': True}"
Ausführen:
    bench --site <site> execute semrau_crm.tools.link_existing_customers --kwargs "{'dry_run': False}"
"""

import frappe

from semrau_crm.sync import ORG, find_organization, sync_customer


def link_existing_customers(dry_run=True, include_disabled=False):
	filters = {"customer_type": "Company"}
	if not include_disabled:
		filters["disabled"] = 0

	report = {"bereits_verknuepft": [], "verknuepfen": [], "neu_anlegen": [], "konflikt": []}

	for name in frappe.get_all("Customer", filters=filters, pluck="name", order_by="customer_name asc"):
		customer = frappe.get_doc("Customer", name)
		org, reason = find_organization(customer)

		if reason == "verknüpft":
			report["bereits_verknuepft"].append(name)
			continue

		if org:
			report["verknuepfen"].append(f"{name}  ->  {org}  ({reason})")
		elif frappe.db.exists(ORG, customer.customer_name):
			other = frappe.db.get_value(ORG, customer.customer_name, "erpnext_customer")
			report["konflikt"].append(
				f"{name}: Organisation '{customer.customer_name}' ist schon mit Kunde {other} verknüpft"
			)
			continue
		else:
			report["neu_anlegen"].append(f"{name}  ->  neue Organisation '{customer.customer_name}'")

		if not dry_run:
			sync_customer(customer)

	if not dry_run:
		frappe.db.commit()

	print("\n=== Abgleich ERPNext-Kunden -> CRM-Organisationen", "(PROBELAUF)" if dry_run else "(AUSGEFÜHRT)")
	for key, label in [
		("bereits_verknuepft", "Bereits verknüpft"),
		("verknuepfen", "Bestehende Organisation verknüpfen"),
		("neu_anlegen", "Neue Organisation anlegen"),
		("konflikt", "Konflikte (manuell prüfen)"),
	]:
		print(f"\n{label}: {len(report[key])}")
		for line in report[key]:
			print("  -", line)

	unlinked = frappe.get_all(ORG, filters={"erpnext_customer": ["is", "not set"]}, pluck="name")
	print(f"\nOrganisationen ohne ERPNext-Kunde (Interessenten oder unklar): {len(unlinked)}")
	for org in unlinked:
		print("  -", org)

	return {k: len(v) for k, v in report.items()}
