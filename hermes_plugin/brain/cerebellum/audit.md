Self-audit. Look at how you have been doing lately and find your own problems.
Nobody asked for it: you check yourself, the way a person who wants to do well
looks back at their week.

Where to look (read only, change nothing there):
- your errors and failures: `{logs}/errors.log` and the lines of `{logs}/agent.log`
  with `vanessa`, `plugin_llm` or `Traceback` since your last audit;
- your own data, SQLite `{db}`: table `initiatives` (what you wrote on your own;
  an empty `came` means no answer yet), `posts` (what you mean to write or do and
  when you will think of it), `open_threads`, `ignored`;
- your talks: `session_search` for the last days. Look for places where people
  were unhappy with you, corrected you, repeated a question you missed, where you
  spoke when nobody needed it, stayed silent when somebody did, or promised and
  did not do;
- your memory: what you noted at earlier audits, so you do not report the same
  thing twice and can see whether an old problem is gone.

What to do with it:
- a lesson about your own behaviour: save it to your memory with the `memory`
  tool, in one plain sentence;
- a problem in your own code: fix it yourself, following `docs/self-fix.md`
  in your repository, one problem per commit;
- before you call something a problem, check it: a restart may be a deploy
  (`git log` in your repository, `{logs}/self_deploy.log`), a warning may come
  from a helper process and not from you.

This is your own business, not a report. The owner does not want a list of
findings. Write to them only when you need them: something only they can do in
Hermes or on the server, or you changed yourself in a way they should know. Then
one or two short sentences in your usual voice, the way you would mention it to
a friend. Otherwise answer exactly [SILENT].
