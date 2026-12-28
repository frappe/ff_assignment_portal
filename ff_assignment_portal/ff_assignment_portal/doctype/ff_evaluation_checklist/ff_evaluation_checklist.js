frappe.ui.form.on("FF Evaluation Checklist", {
	refresh(frm) {
		frm.trigger("show_assignment_summary");
		frm.trigger("add_next_round_button");
		frm.trigger("add_certify_button");
	},

	show_assignment_summary(frm) {
		frm.toggle_display("assignment_summary", !frm.is_new());
		if (frm.is_new() || !frm.doc.student) return;
		frm.call("get_assignment_summary").then(({ message }) => {
			frm.set_df_property("assignment_summary", "options", message);
		});
	},

	add_next_round_button(frm) {
		if (frm.doc.status != "Evaluation on Hold") return;
		frm.set_intro(
			__("Click <strong>Proceed with Next Round</strong> to start evaluation"),
			"orange"
		);
		frm.add_custom_button(__("Proceed with Next Round"), () => {
			frm.set_value("status", "Assignment Passed");
			frm.save();
		});
	},

	add_certify_button(frm) {
		if (frm.is_new() || frm.doc.status == "Certified") return;
		frm.add_custom_button(__("Certify 🚀"), () => {
			if (frm.doc.status != "Passed") {
				frappe.throw(__("Student must pass evaluation before certificate generation!"));
			}
			frappe.prompt(
				[
					{ label: __("Rating"), fieldname: "rating", fieldtype: "Rating" },
					{ label: __("Summary"), fieldname: "summary", fieldtype: "Small Text" },
				],
				({ rating, summary }) => {
					frm.call("certify", { rating, summary }).then(() => frm.reload_doc());
				}
			);
		});
	},

	pass_assignment(frm) {
		frm.call("pass_final_assignment").then(() => frm.reload_doc());
	},

	request_changes(frm) {
		let feedback =
			"#### The Reviewer has requested the following changes in your final assignment:\n\n";
		for (const item of frm.doc.checklist) {
			if (item.status != "Completed") {
				feedback += "* Feature **Incomplete**: " + item.feature + "\n";
			}
		}
		feedback +=
			"\n\nPlease **resubmit your final assignment** after fixing/completing the above tasks. This should be done before the evaluation call.\n\n";
		feedback += "> Note: You do not need to resubmit the Demo Video.\n\n";
		feedback += "Team Frappe School\n\n";

		const dialog = new frappe.ui.Dialog({
			title: __("Send assignment feedback to student"),
			fields: [
				{
					fieldtype: "Markdown Editor",
					fieldname: "feedback",
					label: __("Requested Changes / Feedback"),
					default: feedback,
				},
			],
			primary_action_label: __("Send"),
			async primary_action(data) {
				// The ID of a user is not always the email.
				const { message: user } = await frappe.db.get_value("User", frm.doc.student, "email");
				frappe
					.call({
						method: "frappe.core.doctype.communication.email.make",
						args: {
							recipients: user.email,
							subject: "[Frappe School] Changes requested on Final Assignment",
							content: frappe.markdown(data.feedback),
							doctype: frm.doc.doctype,
							name: frm.doc.name,
							send_email: 1,
							now: true,
						},
					})
					.then(() => {
						frappe.utils.play_sound("email");
						frappe.show_alert({
							message: __("Feedback sent successfully."),
							indicator: "green",
						});
						dialog.hide();
						frm.set_value("status", "Assignment Changes Requested");
						frm.save();
					});
			},
		});
		dialog.show();
	},

	send_unchecked_topics(frm) {
		frappe.confirm(
			__("Do you want to send an email to the student with unchecked topics?"),
			() => {
				frm.call("send_unchecked_topics").then(() => {
					frappe.show_alert(__("Topics List Sent!"));
					frm.reload_doc();
				});
			}
		);
	},

	pass_evaluation(frm) {
		frappe.confirm(__("Mark the evaluation as passed?"), () => {
			frm.set_value("status", "Passed");
			frm.save();
		});
	},

	fail_evaluation(frm) {
		frappe.confirm(__("Mark the evaluation as failed?"), () => {
			frm.set_value("status", "Failed");
			frm.save();
		});
	},
});
