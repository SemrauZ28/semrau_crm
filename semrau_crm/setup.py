import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

from semrau_crm.sync import LOCKED_FIELDS

# Ausdruck, der die Stammdatenfelder im CRM sperrt, sobald die Organisation
# mit einem ERPNext-Kunden verknüpft ist.
READ_ONLY_RULE = "eval:doc.erpnext_customer"


def after_install():
	setup()


def after_migrate():
	setup()


def setup():
	create_custom_fields(
		{
			"CRM Organization": [
				{
					"fieldname": "erpnext_customer",
					"fieldtype": "Link",
					"label": "ERPNext-Kunde",
					"options": "Customer",
					"insert_after": "organization_name",
					"read_only": 1,
					"unique": 1,
					"no_copy": 1,
					"search_index": 1,
					"description": "Wird automatisch aus ERPNext gesetzt. Stammdaten werden dann nur noch in ERPNext gepflegt.",
				}
			]
		},
		ignore_validate=True,
	)

	for fieldname in LOCKED_FIELDS:
		make_property_setter(
			"CRM Organization",
			fieldname,
			"read_only_depends_on",
			READ_ONLY_RULE,
			"Code",
			validate_fields_for_doctype=False,
		)

	frappe.clear_cache(doctype="CRM Organization")
