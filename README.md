# VanessaAI

<p>
  <img src="Vanessa.png" align="right" width="300" alt="Vanessa"
       style="margin-left: 20px; margin-bottom: 10px;" />

A plugin for [Hermes Agent](https://github.com/NousResearch/hermes-agent)
that turns the agent into Vanessa: a member of a Telegram group, or a person
to talk to in any app that works through the Hermes API. She is sharp, short,
a bit mean when the question is dumb.

</p>

In Telegram she follows the group as a person in a chat does: a call always
reaches her, in a busy chat some messages slip past until she picks them up
later, and she decides herself whether to answer, react or stay quiet. She
remembers people and what they told her. While she is awake thoughts come to
her by themselves, and some she follows; at night she sleeps, rethinks the day and wakes up with what stayed of it. She may
change her own character and code.

The Hermes dashboard gets a Vanessa tab: what she did and why, what she
thought of today, and what she keeps in mind.

The owner can look in from a phone too. When the dashboard has a public https
address (`dashboard.public_url`), a 🧠 button appears in the private chat with
the bot. It opens a mini app with her brain in 3D, what is in each region now and the way
of her last messages through it, what she is doing and her memory. Only the owner can open it, and it only reads.

<br clear="right"/>

## Install

You need a working Hermes (tested on 1.0.6).

```bash
hermes plugins install YevgeniyKapustin/VanessaAI/hermes_plugin --enable
hermes gateway restart
```

Where she talks depends on what Hermes is connected to. Both ways work at the
same time, and she is one person in all of them.

### In an app, through the Hermes API

Nothing to set up: when the app talks to Hermes over its HTTP API
(`api_server`), she answers there. The app keeps its own chat, live text and
buttons. She brings her character, her memory of people, what stayed of her days and what
went on in her other chats. She answers every message there and cannot write
first.

### In Telegram

You need a bot token: `hermes gateway setup`, then restart the gateway.

Switch off Group Privacy for the bot in BotFather, or she will not see
ordinary group messages. Then write «Vanessa, hi» in the group. A
group is open to her after the owner's first word there. The owner is
whoever is in `TELEGRAM_ALLOWED_USERS`; her private chat is the owner's
only.

To let her finish long work without being asked again, switch on
`plugins.entries.vanessa.allow_gateway_injection`: see
[`after-install.md`](hermes_plugin/after-install.md).

With a bot in the same profile Hermes shows answers in the app whole, not word
by word: her Telegram replies are cleaned up before they are sent, and Hermes
holds the live text of the whole profile for that.

### In VRChat

She has a body there: she hears you, answers aloud, turns to your voice, walks, waves
and sees what is before her. For now only in a closed room, alone with you: the game
does not tell whose voice it is.

Her mind stays on the host, the game runs on your Windows computer next to your own
client. How to set it up: [`vrchat/README.md`](vrchat/README.md). She needs an account of
her own, and the Terms of VRChat forbid automated clients, so that account may be banned.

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
