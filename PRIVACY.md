# Privacy

Vanessa is a self-hosted Hermes Agent plugin. Each install runs on its
owner's own server; there is no shared service behind it.

- Data from chats and from connected accounts (such as Google) is kept on
  that server only: in the Hermes data folder and the plugin's SQLite file.
- It is not sold, shared or sent anywhere except to the language model the
  owner has configured in Hermes, to answer and act.
- A Google account connected to an install is used only by that install,
  to read and send mail and to work with its own Calendar, Drive, Docs and
  Sheets when asked or when the agent sees a reason.
- To remove the access, revoke it at https://myaccount.google.com/permissions
  and delete `google_token.json` from the Hermes home.

Questions: open an issue in this repository.
