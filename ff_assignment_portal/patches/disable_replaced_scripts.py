"""The app now does the work of these scripts. Both together would do it twice."""

import frappe

SERVER_SCRIPTS = [
	"Pass Final Assignment",
	"Get FF Assignment Summary for Student",
	"Framework Evaluation: Prevent Scheduling if assignments not complete",
	"Create and Assign Assignment Checklist",
	"Populate",
	"Assign evaluators to documents",
	"Send Email with Topics For Round 2",
	"Send Round 2 Reminder",
	"Certify on Frappe Framework",
]
CLIENT_SCRIPTS = [
	"Add Send Topics List for Round 2 Button",
	"Handle Assignment Reviews",
	"Show Assignment Summary",
]


def execute():
	frappe.db.set_value("Server Script", {"name": ("in", SERVER_SCRIPTS)}, "disabled", 1)
	# A scheduled script has its own job, which runs until it is stopped too.
	frappe.db.set_value("Scheduled Job Type", {"server_script": ("in", SERVER_SCRIPTS)}, "stopped", 1)
	frappe.db.set_value("Client Script", {"name": ("in", CLIENT_SCRIPTS)}, "enabled", 0)
