app_name = "semrau_crm"
app_title = "Semrau CRM"
app_publisher = "Semrau Technik"
app_description = "Anpassungen für Frappe CRM: Kundensynchronisation aus ERPNext und Daten für die Organisationsseite"
app_email = ""
app_license = "mit"

required_apps = ["erpnext", "crm"]

after_install = "semrau_crm.setup.after_install"
after_migrate = "semrau_crm.setup.after_migrate"

doc_events = {
	"Customer": {
		"on_update": "semrau_crm.sync.customer_on_update",
		"after_rename": "semrau_crm.sync.customer_after_rename",
	},
	"CRM Organization": {
		"validate": "semrau_crm.sync.organization_validate",
		"before_rename": "semrau_crm.sync.organization_before_rename",
	},
	"Contact": {
		"validate": "semrau_crm.sync.contact_validate",
	},
}
