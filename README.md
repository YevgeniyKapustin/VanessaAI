# VanessaAI

<p>
  <img src="Vanessa.png" align="right" width="300" alt="Vanessa"
       style="margin-left: 20px; margin-bottom: 10px;" />

A plugin for [Hermes Agent](https://github.com/NousResearch/hermes-agent)
that turns its Telegram bot into Vanessa, a member of a group chat. She is
sharp, short, a bit mean when the question is dumb.

</p>

She reads every message of the group and decides herself whether to
answer, react or stay quiet, the way a person in a chat does. She
remembers people and what they told her. She plans free time of her own;
at night she sleeps, writes her diary and rethinks the day. She may change her own character and code.

The Hermes dashboard gets a Vanessa tab: what she did and why, what she
plans, and what she keeps in mind.

The owner can read her diary from a phone too. When the dashboard has a
public https address (`dashboard.public_url`), a 📖 button appears in the
private chat with the bot. It opens a mini app with the diary, what she is
doing now and her memory. Only the owner can open it, and it only reads.

<br clear="right"/>

## Install

You need a working Hermes (tested on 1.0.6) and a Telegram bot token.

```bash
hermes plugins install YevgeniyKapustin/VanessaAI/hermes_plugin --enable
hermes gateway setup     # Telegram, if it is not connected yet
hermes gateway restart
```

Switch off Group Privacy for the bot in BotFather, or she will not see
ordinary group messages. Then write «Vanessa, hi» in the group. A
group is open to her after the owner's first word there. The owner is
whoever is in `TELEGRAM_ALLOWED_USERS`; her private chat is the owner's
only.

To let her finish long work without being asked again, switch on
`plugins.entries.vanessa.allow_gateway_injection`: see
[`after-install.md`](hermes_plugin/after-install.md).

## Settings

`hermes plugins config vanessa` shows all of them; the list with
descriptions is in [`plugin.yaml`](hermes_plugin/plugin.yaml). The ones
worth knowing:

- `guest_tools`: what everybody except the owner may use. Web search and
  pictures by default. `"*"` means everything, including commands on the
  host, for anyone in the group. Think twice.
- `on_call_chats`: IDs of the groups where she does not follow every
  message, only those with her name, a tag or a reply to her and the 4
  messages after her own words. Put other spellings of the name into
  `call_names`, e.g. `ванесс*`. Needs a gateway restart.
- `work_rules`: a file with rules for work tasks. It stays on your
  machine, not in this repository.
- `vpn_profile`: a WireGuard profile she raises only for the tools that
  need it and drops afterwards.
