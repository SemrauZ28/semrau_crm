# semrau_crm

Anpassungen für Frappe CRM bei Semrau Technik.

## Was die App macht

- **ERPNext ist führend für Kundenstammdaten.** Jeder ERPNext-Kunde (Typ „Company“) bekommt genau eine
  CRM-Organisation. Die Verknüpfung steht im Feld `erpnext_customer` an der Organisation.
- **Synchronisation ERPNext → CRM:** Beim Anlegen oder Ändern eines Kunden wird die Organisation angelegt
  bzw. aktualisiert (Name, Website, Branche, Gebiet, Adresse, Währung).
- **Sperre im CRM:** Bei verknüpften Organisationen sind diese Stammdaten im CRM schreibgeschützt
  (Oberfläche und Backend). Nicht verknüpfte Organisationen (Interessenten) bleiben frei bearbeitbar.
- **Kontakte** bleiben im CRM bearbeitbar. Kontakte einer verknüpften Organisation werden automatisch
  auch mit dem ERPNext-Kunden verknüpft.
- **Daten für die Organisationsseite:** `semrau_crm.api.get_organization_extras` liefert Aufgaben, Calls,
  Angebote, Rechnungen und Dateianhänge einer Organisation (unter Beachtung der Benutzerrechte).
  Die Tabs selbst stecken im Fork der CRM-App (Branch `semrau`).

## Erstabgleich bestehender Daten

Probelauf (ändert nichts, zeigt nur an):

    bench --site <site> execute semrau_crm.tools.link_existing_customers --kwargs "{'dry_run': True}"

Ausführen:

    bench --site <site> execute semrau_crm.tools.link_existing_customers --kwargs "{'dry_run': False}"

## Abhängigkeiten

Benötigt `erpnext` und `crm` auf derselben Site.
