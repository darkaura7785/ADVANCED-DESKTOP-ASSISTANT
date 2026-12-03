---
name: outlook-email-compose
description: Compose Outlook email from Vanessa requests with a manually confirmed recipient and a short, verified workflow.
version: 1.0.0
author: Vanessa
license: MIT
platforms:
  - windows
metadata:
  hermes:
    tags: [outlook, email, compose, windows, ui-automation]
    related_skills: [email-inbox-triage]
---

# Outlook email composition

Use this procedure whenever the user asks Vanessa to compose an Outlook email.

1. Prepare the requested subject and full message body from the command.
2. Show Vanessa's themed compose prompt and ask the user to type the recipient name or email manually. Keep the recipient field blank; do not guess an address. The prompt may prefill the requested subject and must show a readable body preview.
3. Pass the completed task and manually entered recipient to Hermes. Hermes must use Vanessa's connected Windows UI tools to control the visible Outlook window with mouse and keyboard. Inspect once, open New mail, fill To and press Enter to commit the recipient, then reacquire the controls before filling Subject and body because Outlook can rebuild the form.
4. Verify the recipient, subject when supplied, and message body before saving or sending. Never use a blind Tab sequence. If a field cannot be found or verified, leave the message unsent and report what needs attention.
5. For a draft request, save the verified draft. For a send request, show Vanessa's email preview and use the existing cancel window before sending. Report success only after Outlook accepts the send action.

## Keep the workflow fast

- Reuse the already open Outlook window and avoid repeated screenshots or exploratory clicks.
- Keep the entire visible Outlook workflow in Hermes so Vanessa has one consistent desktop control path.
- Reacquire only the field controls that may have changed after recipient resolution.
- Do not restart the entire workflow after a recoverable field update; preserve the composed subject and body.
