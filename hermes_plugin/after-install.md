# Vanessa is installed

In an app that works through the Hermes API she needs only a restart:
`hermes gateway restart`. The rest of this page is for a Telegram bot.

1. Connect Telegram if it is not connected yet: `hermes gateway setup`.
   Put your Telegram ID in the allowed list: that person becomes her owner.
2. In BotFather switch Group Privacy off (`/setprivacy` → Disable), or the bot
   does not see ordinary group messages. Then add the bot to the group again.
3. Restart the gateway: `hermes gateway restart`.
4. Write to her in the group, for example «Vanessa, hi». From that message on
   the group is open to her.

5. Let her finish what she started. Her turn ends with her answer, so after
   «half is done, now the rest» she would stop until somebody writes. With
   this switch she goes on by herself; Hermes leaves it to you, and it costs
   one short model call after each answer:
   `hermes config set plugins.entries.vanessa.allow_gateway_injection true`

What she sets up herself when there is a bot: she turns off Hermes service
messages in Telegram and remembers the groups where the owner spoke to her. Values you have
already set stay as they are. If the plugin is switched off, others in those
groups lose access at once.

Hermes tools (commands, files, work systems) are the owner's. Everybody else
gets web search, pictures, her memory of the chat and reminders. All
settings: `hermes plugins config vanessa`.

## VPN for work systems

Needed if GitLab or a cluster is reachable only over WireGuard. Put the name
or path of the profile in the `vpn_profile` setting, for example
`/etc/wireguard/work.conf`. Needs Linux, `wg-quick` and root.

Then she does it herself: raises the tunnel before a work tool and drops it
5 minutes after the last one (`vpn_idle_minutes`). A tunnel she did not raise
she leaves alone. Which tools need the VPN is listed in `vpn_for`.
