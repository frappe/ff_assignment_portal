from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch

import frappe

from ff_assignment_portal import assignment_summary, certification
from ff_assignment_portal.ff_assignment_portal.doctype.ff_evaluation_checklist import (
	ff_evaluation_checklist as checklist,
)


class Stop(Exception):
	pass


def submission(status="Passed", score=0, **values):
	return frappe._dict(name="SUB-1", status=status, similarity_score=score, **values)


class Patched(TestCase):
	def patch(self, module, *names, **values):
		for name in names:
			patcher = patch.object(module, name, **values)
			setattr(self, name, patcher.start())
			self.addCleanup(patcher.stop)


class TestValidateAssignments(Patched):
	def setUp(self):
		self.patch(certification, "frappe", "get_latest_submission")
		self.patch(certification, "_", side_effect=lambda text: text)
		self.frappe.throw.side_effect = Stop
		self.request = SimpleNamespace(course=certification.FRAMEWORK_COURSE, member="asha@example.com")

	def test_passes_when_each_day_is_passed(self):
		self.get_latest_submission.return_value = submission()
		certification.validate_assignments(self.request)
		self.frappe.throw.assert_not_called()

	def test_the_final_day_must_only_be_submitted(self):
		self.get_latest_submission.side_effect = lambda student, day: submission(
			"Passed" if day < 4 else "Check In Progress"
		)
		certification.validate_assignments(self.request)

	def test_stops_without_a_submission(self):
		self.get_latest_submission.return_value = None
		with self.assertRaises(Stop):
			certification.validate_assignments(self.request)

	def test_stops_when_a_day_is_not_passed(self):
		self.get_latest_submission.return_value = submission("Check In Progress")
		with self.assertRaises(Stop):
			certification.validate_assignments(self.request)

	def test_stops_on_a_copied_assignment(self):
		self.get_latest_submission.return_value = submission(score=50)
		with self.assertRaises(Stop):
			certification.validate_assignments(self.request)
		self.assertIn("plagiarism", self.frappe.throw.call_args.args[0])

	def test_other_courses_have_no_rule(self):
		self.request.course = "erpnext-training"
		certification.validate_assignments(self.request)
		self.get_latest_submission.assert_not_called()


class TestCreateChecklist(Patched):
	def setUp(self):
		self.patch(certification, "frappe")
		self.frappe.db.exists.return_value = False
		self.request = SimpleNamespace(
			course_title="Frappe Framework Certification",
			member="asha@example.com",
			course="frappe-developer-certification",
			evaluator="evaluator@example.com",
			batch_name="batch-1",
			date="2026-01-10",
			start_time="10:00:00",
		)

	def test_makes_an_evaluation_and_its_checklist(self):
		self.frappe.new_doc.return_value.name = "EVAL-1"
		certification.create_checklist(self.request)
		self.assertEqual(self.frappe.new_doc.call_args_list[0].args, ("LMS Certificate Evaluation",))
		self.frappe.new_doc.assert_called_with("FF Evaluation Checklist", lms_evaluation="EVAL-1")

	def test_makes_no_second_evaluation(self):
		self.frappe.db.exists.return_value = True
		certification.create_checklist(self.request)
		self.frappe.new_doc.assert_not_called()

	def test_other_courses_get_no_checklist(self):
		self.request.course_title = "ERPNext Training"
		certification.create_checklist(self.request)
		self.frappe.new_doc.assert_not_called()


class TestReminders(Patched):
	def test_reminds_only_students_on_hold_with_the_deadline_in_two_days(self):
		self.patch(certification, "frappe")
		self.patch(certification, "today", return_value="2026-01-01")
		self.patch(certification, "get_email_address", return_value="asha@example.com")
		self.frappe.get_all.return_value = ["asha-id"]
		certification.send_next_round_reminders()
		filters = self.frappe.get_all.call_args.kwargs["filters"]
		self.assertEqual(str(filters["next_round_deadline"]), "2026-01-03")
		self.assertEqual(filters["status"], "Evaluation on Hold")
		self.assertEqual(self.frappe.sendmail.call_args.kwargs["recipients"], ["asha@example.com"])


class TestSummary(Patched):
	def setUp(self):
		self.patch(assignment_summary, "get_url_to_form", return_value="/desk/submission/SUB-1")

	def test_a_missing_day_says_not_submitted(self):
		self.assertIn("Not Submitted", assignment_summary.get_day_html(2, None))

	def test_the_final_day_links_the_video_and_the_code(self):
		html = assignment_summary.get_day_html(
			4, submission(demo_video="/files/demo.mp4", cloned_to_code_server=1)
		)
		self.assertIn("/files/demo.mp4", html)
		self.assertIn(assignment_summary.CODE_SERVER + "SUB-1", html)

	def test_a_video_value_that_is_not_an_address_gets_no_button(self):
		html = assignment_summary.get_day_html(4, submission(demo_video="javascript:alert(1)"))
		self.assertNotIn("View Video", html)

	def test_text_from_a_student_is_escaped(self):
		html = assignment_summary.get_day_html(1, submission(status="<script>"))
		self.assertNotIn("<script>", html)


class TestChecklist(Patched):
	def setUp(self):
		self.patch(checklist, "frappe", "assign_to", "send_email")
		self.patch(checklist, "get_email_address", side_effect=lambda user: f"{user}@example.com")
		self.patch(checklist, "_", side_effect=lambda text: text)
		self.frappe.throw.side_effect = Stop
		self.document = MagicMock(
			doctype="FF Evaluation Checklist",
			status="Assignment Review Pending",
			lms_evaluation="EVAL-1",
			student="asha@example.com",
			round=1,
			checklist=[SimpleNamespace(status="Completed", feature="REST API")],
		)
		self.document.name = "FF-Checklist-EVAL-1"
		self.document.get_assigned_users.return_value = set()

	def test_a_new_review_is_assigned_to_the_evaluator(self):
		self.frappe.db.get_value.return_value = "evaluator@example.com"
		checklist.FFEvaluationChecklist.assign_evaluator(self.document)
		self.assertEqual(self.assign_to._add.call_count, 2)

	def test_an_assigned_review_is_not_assigned_again(self):
		self.document.get_assigned_users.return_value = {"evaluator@example.com"}
		checklist.FFEvaluationChecklist.assign_evaluator(self.document)
		self.assign_to._add.assert_not_called()

	def test_pass_needs_each_feature_completed(self):
		self.document.checklist[0].status = "Incomplete"
		with self.assertRaises(Stop):
			checklist.FFEvaluationChecklist.pass_final_assignment(self.document)
		self.document.save.assert_not_called()

	def test_pass_marks_the_final_submission_and_the_checklist(self):
		self.frappe.db.get_value.return_value = "SUB-4"
		checklist.FFEvaluationChecklist.pass_final_assignment(self.document)
		self.assertEqual(self.frappe.get_doc.return_value.status, "Passed")
		self.assertEqual(self.document.status, "Assignment Passed")
		self.document.check_permission.assert_called_once_with("write")

	def test_topics_put_the_evaluation_on_hold_for_the_next_round(self):
		self.frappe.db.get_value.return_value = frappe._dict(member="asha-id", member_name="Asha")
		self.document.get_topics_message.return_value = "Hi Asha"
		checklist.FFEvaluationChecklist.send_unchecked_topics(self.document)
		self.assertEqual(self.send_email.call_args.kwargs["recipients"], ["asha-id@example.com"])
		self.assertEqual(self.document.status, "Evaluation on Hold")
		self.assertEqual(self.document.round, 2)

	def test_no_topics_after_the_last_round(self):
		self.document.round = 3
		with self.assertRaises(Stop):
			checklist.FFEvaluationChecklist.send_unchecked_topics(self.document)
		self.send_email.assert_not_called()

	def test_certify_needs_a_passed_evaluation(self):
		with self.assertRaises(Stop):
			checklist.FFEvaluationChecklist.certify(self.document, 1.0, "Good")
		self.frappe.new_doc.assert_not_called()

	def test_certify_gives_the_certificate_as_the_current_user(self):
		self.document.status = "Passed"
		self.frappe.session.user = "evaluator@example.com"
		checklist.FFEvaluationChecklist.certify(self.document, 1.0, "Good")
		self.assertEqual(self.frappe.new_doc.call_args.kwargs["evaluator"], "evaluator@example.com")
		self.assertEqual(self.document.status, "Certified")
