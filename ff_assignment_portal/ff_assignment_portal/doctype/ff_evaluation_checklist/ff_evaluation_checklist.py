import frappe
from frappe import _
from frappe.core.doctype.communication.email import make as send_email
from frappe.desk.form import assign_to
from frappe.model.document import Document
from frappe.utils import add_days, get_email_address, md_to_html, nowdate, today

from ff_assignment_portal.assignment_summary import (
	FINAL_DAY,
	SUBMISSION,
	get_summary_html,
)

EVALUATION = "LMS Certificate Evaluation"
MAX_ROUNDS = 2
DAYS_TO_NEXT_ROUND = 10
FEATURES = [
	"(REST API) Bruno requests shown in demo video",
	"(Filter Link Field) Only shop types that are enabled are shown in shop form",
	"(Background Jobs) Ticket gate numbers should be updated in background job",
	"(Fixtures) Shop type fixtures should be exported correctly",
]


class FFEvaluationChecklist(Document):
	def before_insert(self):
		for feature in FEATURES:
			self.append("checklist", {"feature": feature, "status": "Pending"})

	def on_update(self):
		self.assign_evaluator()

	def assign_evaluator(self):
		"""The evaluator must see a new review in their list."""
		if self.status != "Assignment Review Pending" or self.get_assigned_users():
			return

		evaluator = frappe.db.get_value(EVALUATION, self.lms_evaluation, "evaluator")
		if not evaluator:
			return
		for doctype, name in ((self.doctype, self.name), (EVALUATION, self.lms_evaluation)):
			# The student starts this when they ask for an evaluation, and cannot assign.
			assign_to._add({"assign_to": [evaluator], "doctype": doctype, "name": name}, ignore_permissions=True)

	@frappe.whitelist()
	def get_assignment_summary(self) -> str:
		return get_summary_html(self.student)

	@frappe.whitelist()
	def pass_final_assignment(self):
		self.check_permission("write")
		for item in self.checklist:
			if item.status != "Completed":
				frappe.throw(_("Feature {0} not completed!").format(frappe.bold(item.feature)))

		submission = frappe.db.get_value(
			SUBMISSION, {"user": self.student, "day": str(FINAL_DAY)}, "name", order_by="creation desc"
		)
		if submission:
			document = frappe.get_doc(SUBMISSION, submission)
			document.status = "Passed"
			# An evaluator can change a checklist, and that is the permission to pass the assignment.
			document.save(ignore_permissions=True)
		self.status = "Assignment Passed"
		self.save()

	@frappe.whitelist()
	def send_unchecked_topics(self):
		"""Tell the student what to prepare, and put the evaluation on hold for the next round."""
		self.check_permission("write")
		if self.round > MAX_ROUNDS:
			frappe.throw(_("Maximum rounds ({0}) reached!").format(frappe.bold(self.round)))

		evaluation = frappe.db.get_value(EVALUATION, self.lms_evaluation, ["member", "member_name"], as_dict=True)
		send_email(
			recipients=[get_email_address(evaluation.member)],
			subject="[Frappe School] Changes requested on Final Assignment",
			content=md_to_html(self.get_topics_message(evaluation.member_name)),
			doctype=self.doctype,
			name=self.name,
			cc=[get_email_address(frappe.session.user)],
			send_email=1,
			now=True,
		)
		self.status = "Evaluation on Hold"
		self.round += 1
		self.next_round_deadline = add_days(nowdate(), DAYS_TO_NEXT_ROUND)
		self.save()

	def get_topics_message(self, member_name: str) -> str:
		return f"""
Hi {member_name}!

Here is a list of topics you were not confident in Round {self.round} of your evaluation for Frappe Framework Certification:

{self.get_unchecked_topics()}

{self.additional_feedback or "None"}

Please prepare and practice the above topics for Round {self.round + 1} of the evaluation and re-apply for evaluation **within {DAYS_TO_NEXT_ROUND} days of receiving this email**.

---

Regards

Team Frappe School
"""

	def get_unchecked_topics(self) -> str:
		topics = ""
		for field in self.meta.fields:
			if field.fieldtype != "Check" or self.get(field.fieldname):
				continue
			topics += f"\n* {field.label}"
			if field.description:
				topics += f"({field.description})"
			if field.documentation_url:
				topics += f" - [resource link]({field.documentation_url})"
		return topics

	@frappe.whitelist()
	def certify(self, rating: float | None = None, summary: str | None = None):
		"""Pass the evaluation and give the certificate. The evaluator is the user who certifies."""
		self.check_permission("write")
		if self.status != "Passed":
			frappe.throw(_("Student must pass evaluation before certificate generation!"))

		evaluation = frappe.get_doc(EVALUATION, self.lms_evaluation)
		evaluation.update({"status": "Pass", "rating": rating, "summary": summary})
		evaluation.save()
		frappe.new_doc(
			"LMS Certificate",
			evaluator=frappe.session.user,
			issue_date=today(),
			member=evaluation.member,
			course=evaluation.course,
			batch_name=evaluation.batch_name,
			published=1,
		).insert()
		self.status = "Certified"
		self.save()
