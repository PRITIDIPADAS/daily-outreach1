# Security, privacy and recipient preferences

- Never commit .env, downloaded Google OAuth client JSON, .gmail-token.json, OAuth refresh tokens, encryption keys, plaintext contact CSVs, personal notes, or CV URLs.
- The public repository may contain only Fernet-encrypted private/*.enc data. The encryption key belongs only in the local environment and the GitHub Actions secret DATA_ENCRYPTION_KEY.
- Keep data/contacts.csv and data/do_not_contact.txt local. Re-encrypt after changing either file.
- A listed faculty email address alone does not establish permission for unsolicited messages. Only set permission_checked=yes when an official page explicitly invites relevant student/research enquiries or the professor has directly agreed to contact. Record the evidence URL in permission_source_url.
- The sender requires a current official faculty-profile URL, a research check, an explicit invitation check, and deliberate selection.
- Gmail Sent is checked before a send. Each recipient is recorded in the encrypted ledger after the first send and is never contacted again by this workflow.
- The sender is capped at 100 messages in a rolling 24-hour period and spaces successful sends by 15 seconds.
- Never send a follow-up. If someone declines or asks not to be contacted, add their address to the local suppression file and re-encrypt it.
- Do not attempt to work around Gmail or institutional sending restrictions. The workflow stops on API errors.
- The script does not parse replies or message contents. Its no-repeat rule means it will not send another message to an address already contacted, whether or not that person replies.
