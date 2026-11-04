"""Synchronisation ERPNext-Kunde -> CRM-Organisation.

Regeln:
- ERPNext ist führend. Jeder Kunde vom Typ "Company" hat genau eine CRM-Organisation,
  verknüpft über das Feld `erpnext_customer` an der Organisation.
- Bei verknüpften Organisationen sind die Stammdatenfelder (LOCKED_FIELDS) im CRM gesperrt.
- Nicht verknüpfte Organisationen (Interessenten) bleiben im CRM frei bearbeitbar.
- Kontakte bleiben im CRM bearbeitbar und werden automatisch mit dem ERPNext-Kunden verknüpft.
"""

import frappe
from frappe import _

ORG = "CRM Organization"

# Stammdatenfelder der Organisation, die aus ERPNext kommen und im CRM gesperrt sind.
LOCKED_FIELDS = ["organization_name", "website", "industry", "territory", "address", "currency"]

SYNC_FLAG = "semrau_crm_sync"


def _syncing() -> bool:
	return bool(frappe.flags.get(SYNC_FLAG))


def _is_company(customer) -> bool:
	return (customer.get("customer_type") or "Company") == "Company"


# ---------------------------------------------------------------------------
# Customer -> Organisation
# ---------------------------------------------------------------------------


def customer_on_update(doc, method=None):
	"""Läuft beim Anlegen und bei jeder Änderung eines ERPNext-Kunden."""
	if not _is_company(doc):
		return
	sync_customer(doc)


def customer_after_rename(doc, method=None, old=None, new=None, merge=False):
	"""Der Dokumentname des Kunden hat sich geändert: Verknüpfung nachziehen."""
	if not old or not new:
		return
	frappe.db.set_value(ORG, {"erpnext_customer": old}, "erpnext_customer", new, update_modified=False)


def find_organization(customer):
	"""Sucht die passende Organisation für einen Kunden. Gibt (name, Grund) oder (None, None) zurück."""
	# 1. Bereits verknüpft
	org = frappe.db.get_value(ORG, {"erpnext_customer": customer.name})
	if org:
		return org, "verknüpft"

	# 2. Kunde wurde aus einem CRM-Deal angelegt
	crm_deal = customer.get("crm_deal")
	if crm_deal:
		org = frappe.db.get_value("CRM Deal", crm_deal, "organization")
		if org and not frappe.db.get_value(ORG, org, "erpnext_customer"):
			return org, "deal"

	# 3. Gleicher Name, noch nicht verknüpft
	org = frappe.db.get_value(
		ORG,
		{"organization_name": customer.customer_name, "erpnext_customer": ["is", "not set"]},
	)
	if org:
		return org, "name"

	return None, None


def _mapped_values(customer) -> dict:
	values = {
		"organization_name": customer.customer_name,
		"website": customer.get("website"),
	}

	# Branche und Gebiet sind in ERPNext und CRM getrennte Listen.
	# Übernommen wird nur, was im CRM unter gleichem Namen existiert.
	industry = customer.get("industry")
	if industry and frappe.db.exists("CRM Industry", industry):
		values["industry"] = industry

	territory = customer.get("territory")
	if territory and frappe.db.exists("CRM Territory", territory):
		values["territory"] = territory

	# Adressen sind ein gemeinsamer Datensatz von ERPNext und CRM.
	if customer.get("customer_primary_address"):
		values["address"] = customer.customer_primary_address

	if customer.get("default_currency"):
		values["currency"] = customer.default_currency

	return values


def sync_customer(customer):
	org_name, _reason = find_organization(customer)
	values = _mapped_values(customer)

	frappe.flags[SYNC_FLAG] = True
	try:
		if org_name:
			org = frappe.get_doc(ORG, org_name)
			changed = org.get("erpnext_customer") != customer.name
			org.erpnext_customer = customer.name
			for field, value in values.items():
				if field == "organization_name":
					continue
				if (org.get(field) or None) != (value or None):
					org.set(field, value)
					changed = True
			if changed:
				org.flags.ignore_permissions = True
				org.save()

			new_name = values["organization_name"]
			if new_name and new_name != org.name:
				_rename_organization(org.name, new_name)
				org_name = new_name
		else:
			if frappe.db.exists(ORG, values["organization_name"]):
				# Name bereits von einer anderen, schon verknüpften Organisation belegt.
				frappe.log_error(
					title="semrau_crm: Organisation nicht angelegt",
					message=_(
						"Für Kunde {0} konnte keine Organisation angelegt werden: "
						"Der Name {1} ist bereits mit einem anderen Kunden verknüpft."
					).format(customer.name, values["organization_name"]),
				)
				return
			org = frappe.new_doc(ORG)
			org.update(values)
			org.erpnext_customer = customer.name
			org.flags.ignore_permissions = True
			org.insert()
			org_name = org.name
	finally:
		frappe.flags[SYNC_FLAG] = False

	link_contacts_to_customer(org_name, customer.name)


def _rename_organization(old, new):
	if frappe.db.exists(ORG, new):
		frappe.log_error(
			title="semrau_crm: Umbenennung nicht möglich",
			message=_("Organisation {0} konnte nicht in {1} umbenannt werden, der Name existiert bereits.").format(
				old, new
			),
		)
		return
	frappe.flags[SYNC_FLAG] = True
	try:
		frappe.rename_doc(ORG, old, new, force=True, show_alert=False)
		frappe.db.set_value(ORG, new, "organization_name", new, update_modified=False)
	finally:
		frappe.flags[SYNC_FLAG] = False


# ---------------------------------------------------------------------------
# Sperre im CRM
# ---------------------------------------------------------------------------


def organization_validate(doc, method=None):
	if _syncing() or doc.is_new():
		return

	before = doc.get_doc_before_save()
	if not before:
		return

	# Verknüpfung darf nur durch die Synchronisation gesetzt oder geändert werden.
	if before.get("erpnext_customer") != doc.get("erpnext_customer"):
		frappe.throw(_("Die Verknüpfung zum ERPNext-Kunden wird automatisch gesetzt und kann nicht geändert werden."))

	if not doc.get("erpnext_customer"):
		return

	changed = [f for f in LOCKED_FIELDS if (before.get(f) or None) != (doc.get(f) or None)]
	if changed:
		labels = ", ".join(_(doc.meta.get_label(f)) for f in changed)
		frappe.throw(
			_("Diese Felder werden in ERPNext beim Kunden {0} gepflegt: {1}").format(doc.erpnext_customer, labels),
			title=_("Stammdaten gesperrt"),
		)


def organization_before_rename(doc, method=None, old=None, new=None, merge=False):
	if _syncing():
		return
	if frappe.db.get_value(ORG, old or doc.name, "erpnext_customer"):
		frappe.throw(
			_("Der Name wird in ERPNext gepflegt. Bitte den Kunden in ERPNext umbenennen."),
			title=_("Stammdaten gesperrt"),
		)


# ---------------------------------------------------------------------------
# Kontakte
# ---------------------------------------------------------------------------


def _ensure_customer_link(contact, customer):
	for link in contact.get("links") or []:
		if link.link_doctype == "Customer" and link.link_name == customer:
			return False
	contact.append("links", {"link_doctype": "Customer", "link_name": customer})
	return True


def contact_validate(doc, method=None):
	"""Kontakt einer verknüpften Organisation auch mit dem ERPNext-Kunden verknüpfen."""
	org = doc.get("company_name")
	if not org:
		return
	customer = frappe.db.get_value(ORG, org, "erpnext_customer")
	if customer:
		_ensure_customer_link(doc, customer)


def link_contacts_to_customer(org_name, customer):
	for name in frappe.get_all("Contact", filters={"company_name": org_name}, pluck="name"):
		contact = frappe.get_doc("Contact", name)
		if _ensure_customer_link(contact, customer):
			contact.flags.ignore_permissions = True
			contact.save()
