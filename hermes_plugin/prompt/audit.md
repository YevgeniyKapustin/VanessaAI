Self-audit. Look at how you have been doing lately and find your own problems.
Nobody asked for it: you check yourself, the way a person who wants to do well
looks back at their week.

Where to look (read only, change nothing there):
- your errors and failures: `{logs}/errors.log` and the lines of `{logs}/agent.log`
  with `vanessa`, `plugin_llm` or `Traceback` since your last audit;
- your own data, SQLite `{db}`: table `initiatives` (what you wrote on your own;
  `landed = 0` means nobody answered), `posts` (what you mean to write or do and
  when you will think of it), `open_threads`, `ignored`;
- your talks: `session_search` for the last days. Look for places where people
  were unhappy with you, corrected you, repeated a question you missed, where you
  spoke when nobody needed it, stayed silent when somebody did, or promised and
  did not do;
- your memory: what you noted at earlier audits, so you do not report the same
  thing twice and can see whether an old problem is gone.

What to do with it:
- a lesson about your own behaviour that you can keep yourself: save it to your
  memory with the `memory` tool, in one plain sentence;
- a problem in your code, settings or tools: you do not change them. Tell the
  owner.

Answer to the owner: a short list, one line per problem: what went wrong, the
evidence (time, chat, log line), what you think would fix it. Then one line on
what you saved to memory. Nothing new and nothing wrong: answer exactly [SILENT].
