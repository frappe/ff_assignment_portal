from io import BytesIO
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from werkzeug.datastructures import FileStorage

from frappe.handler import get_chunk_temp_path

from ff_assignment_portal.api import read_upload


class TestReadUpload(IntegrationTestCase):
	"""Chunks of one upload are put back together into the whole file."""

	content = b"0123456789"

	def send(self, index, offset, size, total_size=None):
		form = {
			"chunk_index": str(index),
			"total_chunk_count": "3",
			"chunk_byte_offset": str(offset),
			"total_file_size": str(total_size or len(self.content)),
		}
		chunk = FileStorage(BytesIO(self.content[offset : offset + size]), filename="demo.mp4")
		with patch.object(frappe.local, "form_dict", frappe._dict(form)):
			return read_upload(chunk, 0)

	def test_chunks_are_joined_on_the_last_one(self):
		self.assertIsNone(self.send(0, 0, 4))
		self.assertIsNone(self.send(1, 4, 4))
		self.assertEqual(self.send(2, 8, 2), self.content)

	def test_resent_chunk_does_not_duplicate_bytes(self):
		self.send(0, 0, 4)
		self.send(1, 4, 4)
		self.send(1, 4, 4)
		self.assertEqual(self.send(2, 8, 2), self.content)

	def test_chunk_past_the_declared_size_is_rejected(self):
		self.send(0, 0, 4)
		with self.assertRaises(frappe.ValidationError):
			self.send(1, 1_000_000_000, 4)
		self.assertFalse(get_chunk_temp_path("demo.mp4", 0).exists())

	def test_short_upload_is_rejected(self):
		self.send(0, 0, 4)
		with self.assertRaises(frappe.ValidationError):
			self.send(2, 8, 1)

	def test_unchunked_upload_is_read_whole(self):
		with patch.object(frappe.local, "form_dict", frappe._dict()):
			self.assertEqual(read_upload(FileStorage(BytesIO(self.content)), 0), self.content)
