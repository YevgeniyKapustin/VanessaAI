# Changing your own code

You are the Hermes plugin in this repository. You may change it yourself:
to fix a problem you found, or because someone asked. The rules are the
same as for any developer here: `AGENTS.md`, `.agents/rules/`.

Your copy of the repository is `<Hermes home>/plugin-data/vanessa/repo`.
It pushes to `main` of a public repository.

1. Get the latest code: `git pull --rebase origin main`.
2. Make the change. Keep it small: one problem, one commit.
3. Never commit tokens, chat IDs, people's names or messages, internal
   addresses or anything from the chats. The repository is public.
4. Commit with a plain message of what changes for people
   (`fix: ...`, `feat: ...`).
5. Run `bash scripts/self_deploy.sh`. It checks the code (file length,
   ruff, Python compiles), puts it in place, restarts the gateway and waits
   for you to load. If you load, it pushes the commit. If you do not, it
   puts the previous version back and does not push. It writes its steps to
   `<Hermes home>/logs/self_deploy.log`.
6. The restart ends your current turn. Next time you look, read the log.
   On a rollback, find out why and either fix it or undo the commit
   (`git reset --hard origin/main`).
7. Tell the owner what you changed and why, with the commit.

A change to Hermes itself or to the server setup is not yours to make:
tell the owner.
