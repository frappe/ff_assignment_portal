"""The summary of the assignments of a student, for the evaluator."""

import frappe
from frappe.utils import escape_html, get_url_to_form

from ff_assignment_portal import assignment_icons as icons

SUBMISSION = "FF Assignment Submission"
DAYS = range(1, 5)
FINAL_DAY = 4
CODE_SERVER = "https://code.frappe.school/?folder=/home/school/ff-assignments/"
FIELDS = ["name", "day", "status", "demo_video", "similarity_score", "cloned_to_code_server"]


def get_latest_submission(student: str, day: int):
	submissions = frappe.get_all(
		SUBMISSION,
		filters={"user": student, "day": str(day)},
		fields=FIELDS,
		order_by="creation desc",
		limit=1,
	)
	return submissions[0] if submissions else None


def get_summary_html(student: str) -> str:
	return "".join(get_day_html(day, get_latest_submission(student, day)) for day in DAYS)


def get_day_html(day: int, submission) -> str:
	if not submission:
		return row(f"<strong class='ml-2'>Day {day} </strong>: <em>Not Submitted</em> {icons.MISSING}")

	icon = icons.PASSED if submission.status == "Passed" else icons.WARNING
	if submission.similarity_score == 100:
		icon = icons.FLAG
	html = row(
		f"{button(get_url_to_form(SUBMISSION, submission.name), 'View')}"
		f"<strong class='ml-2'>Day {day} </strong>: "
		f"<em>{escape_html(submission.status)} (Similarity Score: {submission.similarity_score})</em> {icon}"
	)
	if day == FINAL_DAY and is_link(submission.demo_video):
		html += row(
			f"{button(submission.demo_video, 'View Video', new_tab=True)}"
			f"<strong class='ml-2'>Demo Video</strong> {icons.VIDEO}"
		)
	if day == FINAL_DAY and submission.cloned_to_code_server:
		html += row(f"{button(CODE_SERVER + submission.name, 'Open in Code Server', new_tab=True)} {icons.CODE}")
	return html


def is_link(url: str | None) -> bool:
	"""The student gives this value, so show it only when it is a file or a web address."""
	return bool(url) and url.startswith(("/", "https://", "http://"))


def row(content: str) -> str:
	return f"<div class='mb-1'>{content}</div>"


def button(url: str, label: str, new_tab: bool = False) -> str:
	target = " target='_blank'" if new_tab else ""
	return f"<a class='btn btn-secondary btn-default btn-sm'{target} href='{escape_html(url)}'>{label}</a>"
