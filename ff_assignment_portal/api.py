import frappe
from frappe import _

from mimetypes import guess_type
from frappe.handler import get_chunk_temp_path
from frappe.storage.upload import check_declared_size
from frappe.utils import cint


@frappe.whitelist()
def get_assignments_summary():
	"""Returns passed/failed for current user and each day"""
	summary = {}
	for day in range(1, 4):
		summary[f"day-{day}"] = has_passed_assignment(day)
	return summary


def has_passed_assignment(day):
	"""Returns passed/failed for current user and given day"""
	return bool(
		frappe.db.exists(
			"FF Assignment Submission",
			{
				"user": frappe.session.user,
				"day": day,
				"status": "Passed",
			},
		)
	)


@frappe.whitelist()
def upload_assignment_submission():
	"""Handles zip file upload for assignment submission"""
	files = frappe.request.files
	is_private = frappe.form_dict.is_private
	doctype = frappe.form_dict.doctype
	docname = frappe.form_dict.docname
	fieldname = frappe.form_dict.fieldname
	file_url = frappe.form_dict.file_url
	folder = frappe.form_dict.folder or "Home"
	filename = frappe.form_dict.file_name
	content = None

	if "file" in files:
		file = files["file"]
		filename = file.filename

		content_type = guess_type(filename)[0] or ""

		if content_type not in ("application/zip", "video/mp4", "video/quicktime"):
			if "video" in content_type:
				frappe.throw(f"Only {frappe.bold('mp4')} or {frappe.bold('mov')} files supported for videos.")
			else:
				frappe.throw("Only zip files are allowed")

		content = read_upload(file, is_private)
		if content is None:
			return

	frappe.local.uploaded_file = content
	frappe.local.uploaded_filename = filename

	return frappe.get_doc(
		{
			"doctype": "File",
			"attached_to_doctype": doctype,
			"attached_to_name": docname,
			"attached_to_field": fieldname,
			"folder": folder,
			"file_name": filename,
			"file_url": file_url,
			"is_private": cint(is_private),
			"content": content,
		}
	).save(ignore_permissions=True)


def read_upload(file, is_private):
	"""Return the whole file, or None while more of its chunks are still to come.

	Pilot's nginx refuses requests over 50 MB, so the portal sends files in chunks.
	"""
	if frappe.form_dict.chunk_index is None:
		return file.stream.read()

	index = int(frappe.form_dict.chunk_index)
	offset = int(frappe.form_dict.chunk_byte_offset)
	total_size = int(frappe.form_dict.total_file_size)
	check_declared_size(total_size)

	temp_path = get_chunk_temp_path(file.filename, is_private)
	chunk = file.stream.read()
	if offset < 0 or offset + len(chunk) > total_size:
		temp_path.unlink(missing_ok=True)
		frappe.throw(_("This chunk does not fit inside the file. Please upload the file again."))

	# Writing at the chunk's offset, not appending, keeps a resent chunk from duplicating bytes.
	with temp_path.open("r+b" if index else "wb") as f:
		f.seek(offset)
		f.write(chunk)
		f.truncate()

	if index < int(frappe.form_dict.total_chunk_count) - 1:
		return None

	content = temp_path.read_bytes()
	temp_path.unlink()
	if len(content) != total_size:
		frappe.throw(_("The upload was incomplete. Please upload the file again."))
	return content


@frappe.whitelist()
def get_solution_status(problem):
	current_user = frappe.session.user
	already_attempted = frappe.db.exists(
		"SQL Problem Solution", {"problem": problem, "student": current_user}
	)

	summary = frappe._dict({"status": "Not Attempted"})

	if already_attempted:
		attempt_name = already_attempted
		status, last_submitted_query, feedback = frappe.db.get_value(
			"SQL Problem Solution",
			attempt_name,
			["status", "last_submitted_query", "feedback"],
		)
		summary.status = status
		summary.last_submitted_query = last_submitted_query
		summary.feedback = feedback

	return summary


@frappe.whitelist()
def submit_sql_solution(problem, solution):
	current_user = frappe.session.user
	already_attempted = frappe.db.exists(
		"SQL Problem Solution", {"problem": problem, "student": current_user}
	)

	if already_attempted:
		attempt_name = already_attempted
		solution_doc = frappe.get_doc("SQL Problem Solution", attempt_name)
	else:
		solution_doc = frappe.new_doc("SQL Problem Solution")
		solution_doc.student = current_user
		solution_doc.problem = problem

	solution_doc.last_submitted_query = solution
	solution_doc.save(ignore_permissions=True)

	return solution_doc
