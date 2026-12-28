"""The rules of the Frappe Framework certification on evaluation requests."""

import frappe
from frappe import _
from frappe.utils import add_days, format_date, get_email_address, today

from ff_assignment_portal.assignment_summary import (
	DAYS,
	FINAL_DAY,
	get_latest_submission,
)

FRAMEWORK_COURSE = "frappe-developer-certification"
CHECKLIST = "FF Evaluation Checklist"
EVALUATION = "LMS Certificate Evaluation"
PLAGIARISM_SCORE = 50
REMINDER_DAYS = 2
SCHOOL_EMAIL = "school@frappe.io"


def validate_assignments(request, method=None):
	"""A student can ask for an evaluation only after the assignments."""
	if request.course != FRAMEWORK_COURSE:
		return

	for day in DAYS:
		submission = get_latest_submission(request.member, day)
		if not submission:
			if day == FINAL_DAY:
				frappe.throw(_("You must submit Day {0} assignment before scheduling an evaluation.").format(day))
			frappe.throw(
				_("You must submit and pass Day {0} assignment before scheduling an evaluation.").format(day)
			)
		if submission.status == "Passed" and (submission.similarity_score or 0) >= PLAGIARISM_SCORE:
			frappe.throw(
				_(
					"Our system has detected plagiarism in Day {0} of your assignment, which violates the"
					" evaluation guidelines. You cannot schedule an evaluation."
				).format(day)
			)
		if day != FINAL_DAY and submission.status != "Passed":
			frappe.throw(_("You must pass Day {0} assignment before scheduling an evaluation.").format(day))


def create_checklist(request, method=None):
	"""Each Framework evaluation gets a checklist for the evaluator."""
	if "framework" not in (request.course_title or "").lower():
		return

	details = {
		"member": request.member,
		"course": request.course,
		"evaluator": request.evaluator,
		"batch_name": request.batch_name,
	}
	if frappe.db.exists(EVALUATION, details):
		return

	# The student makes the request and has no permission on these documents.
	evaluation = frappe.new_doc(EVALUATION, date=request.date, start_time=request.start_time, **details)
	evaluation.insert(ignore_permissions=True)
	frappe.new_doc(CHECKLIST, lms_evaluation=evaluation.name).insert(ignore_permissions=True)


def send_next_round_reminders():
	"""Remind the students who must schedule the next round in two days."""
	deadline = add_days(today(), REMINDER_DAYS)
	students = frappe.get_all(
		CHECKLIST,
		filters={"next_round_deadline": deadline, "status": "Evaluation on Hold"},
		pluck="student",
	)
	for student in students:
		frappe.sendmail(
			subject="[REMINDER] Two days remaining to get evaluated for Frappe Framework Certification!",
			recipients=[get_email_address(student)],
			cc=[SCHOOL_EMAIL],
			message=get_reminder(deadline),
			as_markdown=True,
		)


def get_reminder(deadline) -> str:
	return f"""Hi 👋🏼

This is a final reminder for you to schedule your next evaluation round before **{format_date(deadline)}**. Please note
that we won't be taking any more evaluations after this date.

*Note: Please visit your batch dashboard page to schedule the evaluation.*

---

Team Frappe School

[school.frappe.io](https://school.frappe.io)
"""
