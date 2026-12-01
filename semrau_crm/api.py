"""Daten für die zusätzlichen Tabs der Organisationsseite im CRM.

Alle Abfragen laufen über frappe.get_list und respektieren damit die Rechte des Benutzers.
Wer z. B. keine Rechnungen lesen darf, bekommt eine leere Liste und den Hinweis `no_permission`.
"""

import frappe

ORG = "CRM Organization"
LIMIT = 200


def _section(doctype: str, rows_fn) -> dict:
	if not frappe.db.exists("DocType", doctype):
		return {"rows": [], "available": False}
	if not frappe.has_permission(doctype, "read"):
		return {"rows": [], "no_permission": True}
	return {"rows": rows_fn()}


@frappe.whitelist()
def get_organization_extras(organization: str) -> dict:
	frappe.has_permission(ORG, "read", doc=organization, throw=True)

	deals = frappe.get_list("CRM Deal", filters={"organization": organization}, pluck="name", limit=0)
	contacts = frappe.get_list("Contact", filters={"company_name": organization}, pluck="name", limit=0)

	customers = set()
	org_customer = frappe.db.get_value(ORG, organization, "erpnext_customer")
	if org_customer:
		customers.add(org_customer)
	# Feld existiert nur, wenn die ERPNext-Integration im CRM aktiviert wurde.
	if deals and frappe.get_meta("CRM Deal").has_field("erpnext_customer"):
		for c in frappe.get_all(
			"CRM Deal", filters={"name": ["in", deals], "erpnext_customer": ["is", "set"]}, pluck="erpnext_customer"
		):
			customers.add(c)
	customers = list(customers)

	return {
		"tasks": _section("CRM Task", lambda: _tasks(deals)),
		"calls": _section("CRM Call Log", lambda: _calls(deals, contacts)),
		"quotations": _section("Quotation", lambda: _quotations(deals, customers)),
		"invoices": _section("Sales Invoice", lambda: _invoices(customers)),
		"files": _section("File", lambda: _files(organization, deals, contacts)),
	}


def _tasks(deals):
	if not deals:
		return []
	return frappe.get_list(
		"CRM Task",
		filters={"reference_doctype": "CRM Deal", "reference_docname": ["in", deals]},
		fields=["name", "title", "status", "priority", "due_date", "assigned_to", "reference_docname"],
		order_by="modified desc",
		limit=LIMIT,
	)


def _contact_numbers(contacts):
	if not contacts:
		return []
	numbers = set()
	for row in frappe.get_all(
		"Contact Phone", filters={"parenttype": "Contact", "parent": ["in", contacts]}, pluck="phone"
	):
		if row:
			numbers.add(row.strip())
	for row in frappe.get_all("Contact", filters={"name": ["in", contacts]}, fields=["mobile_no", "phone"]):
		for n in (row.mobile_no, row.phone):
			if n:
				numbers.add(n.strip())
	return list(numbers)


def _calls(deals, contacts):
	fields = [
		"name",
		"type",
		"status",
		"start_time",
		"duration",
		"from",
		"to",
		"reference_doctype",
		"reference_docname",
		"creation",
	]
	calls = {}

	if deals:
		for row in frappe.get_list(
			"CRM Call Log",
			filters={"reference_doctype": "CRM Deal", "reference_docname": ["in", deals]},
			fields=fields,
			limit=LIMIT,
		):
			calls[row.name] = row

	numbers = _contact_numbers(contacts)
	if numbers:
		for row in frappe.get_list(
			"CRM Call Log",
			or_filters=[["from", "in", numbers], ["to", "in", numbers]],
			fields=fields,
			limit=LIMIT,
		):
			calls[row.name] = row

	return sorted(calls.values(), key=lambda r: r.get("start_time") or r.get("creation"), reverse=True)[:LIMIT]


def _quotations(deals, customers):
	or_filters = []
	if deals:
		or_filters.append(["crm_deal", "in", deals])
	if customers:
		or_filters.append(["party_name", "in", customers])
	if not or_filters:
		return []
	return frappe.get_list(
		"Quotation",
		filters={"docstatus": ["!=", 2]},
		or_filters=or_filters,
		fields=["name", "transaction_date", "valid_till", "grand_total", "currency", "status", "docstatus", "crm_deal"],
		order_by="transaction_date desc",
		limit=LIMIT,
	)


def _invoices(customers):
	if not customers:
		return []
	return frappe.get_list(
		"Sales Invoice",
		filters={"customer": ["in", customers], "docstatus": ["!=", 2]},
		fields=[
			"name",
			"posting_date",
			"due_date",
			"grand_total",
			"outstanding_amount",
			"currency",
			"status",
			"docstatus",
		],
		order_by="posting_date desc",
		limit=LIMIT,
	)


def _files(organization, deals, contacts):
	targets = [(ORG, [organization]), ("CRM Deal", deals), ("Contact", contacts)]
	files = []
	for doctype, names in targets:
		if not names:
			continue
		files += frappe.get_list(
			"File",
			filters={"attached_to_doctype": doctype, "attached_to_name": ["in", names], "is_folder": 0},
			fields=[
				"name",
				"file_name",
				"file_url",
				"file_size",
				"is_private",
				"attached_to_doctype",
				"attached_to_name",
				"creation",
			],
			order_by="creation desc",
			limit=LIMIT,
		)
	return sorted(files, key=lambda r: r.creation, reverse=True)[:LIMIT]
