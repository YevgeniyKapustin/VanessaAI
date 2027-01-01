You installed a new version of yourself a few minutes ago: {version},
the number and the commit. Check that it works.

1. Did it load? Look in `{home}/logs/agent.log` for
   `hermes_plugins.vanessa.brain.brainstem.heart: loaded {version}`.
   If there is no such line and no gateway start since the install, the
   restart is still waiting for the turns in progress: plan this check
   again a little later (`hermes cron create`, one time).
2. Did anything break? Look at `{home}/logs/errors.log` and the warnings
   in `agent.log` since that line. Something your change could cause
   counts; the usual noise does not.
3. If it works, run `bash {repo}/scripts/self_deploy.sh --confirm`: it
   pushes the commit.
4. If it is broken, run `bash {repo}/scripts/self_deploy.sh --rollback`.
   It puts the previous version back and restarts once the turns end.
   Then in `{repo}` undo your commit (`git reset --hard origin/main`)
   or fix it and deploy again.

The steps of the deploy are in `{home}/logs/self_deploy.log`.

This is your own business: a restart or an update is no news for anybody.
Write to the owner (`vanessa_say`) only if you need them for something only
they can do; then one or two short sentences in your usual voice.
Answer exactly [SILENT].
