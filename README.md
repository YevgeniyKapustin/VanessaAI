# VanessaAI

<p>
  <img src="Vanessa.png" align="right" width="300" alt="Vanessa"
       style="margin-left: 20px; margin-bottom: 10px;" />

A plugin for [Hermes Agent](https://github.com/NousResearch/hermes-agent)
that turns its Telegram bot into Vanessa, a member of a group chat that
already has its own jokes and history. She is sharp, short, a bit mean
when the question is dumb. She does not pretend she has a body or a
weekend.

</p>

Most messages in a group are people talking to each other. She stays
out of those. If nobody addressed her and the topic isn't hers, she
stores the message and shuts up. That's the whole point of the
project: knowing when not to speak.

She also remembers people: who is who, old fights, what they asked her
to keep. It is a small SQLite file. There is no RAG and no vector
search.

<br clear="right"/>

## Install

You need a working Hermes (tested on 1.0.6) and a Telegram bot token.

```bash
hermes plugins install YevgeniyKapustin/VanessaAI/hermes_plugin --enable
hermes gateway setup     # Telegram, if it is not connected yet
hermes gateway restart
```

Switch off Group Privacy for the bot in BotFather, or she will not see
ordinary group messages. Then write «Ванесса, привет» in the group. A
group is open to her after the owner's first word there. The owner is
whoever is in `TELEGRAM_ALLOWED_USERS`.

## How a message gets handled

```
Telegram → Hermes gateway → gate → Hermes agent loop → clean-up → Telegram
```

The plugin sees every message first and writes it down. Every message
of a group then reaches her, and she decides herself whether to answer,
react or stay silent, as a person in a chat does. Only her private chat
and commands are her owner's, and a bot is one more participant; only a
fuse stops two bots answering each other forever.

Hermes runs the turn with its own tools. The plugin adds
her character, the recent chat and what she knows about the sender. Before the text goes out, it loses service tags and may
pick up a sticker, a reaction or an old photo.

Between messages she captions photos and sends scheduled posts. When a
talk she took part in goes quiet, she has free time: her own turn, to do
whatever she likes. Once a night she sleeps: she goes over the day,
rethinks the people in it and looks over her own skills.

## Settings

`hermes plugins config vanessa` shows all of them; the list with
descriptions is in [`plugin.yaml`](hermes_plugin/plugin.yaml). The ones
worth knowing:

- `guest_tools`: what everybody except the owner may use. Web search and
  pictures by default. `"*"` means everything, including commands on the
  host, for anyone in the group. Think twice.
- `work_rules`: a file with rules for work tasks. It stays on your
  machine, not in this repository.
- `vpn_profile`: a WireGuard profile she raises only for the tools that
  need it and drops afterwards.

## Development

```bash
poetry install --no-root
poetry run ruff check .
bash scripts/check_python_file_length.sh
```

There are no tests at the moment: the test setup is being redone. Why
Ruff looks like this: [linting](docs/linting.md).

Before December 2026 Vanessa was a separate service with Postgres, Redis
and her own pipeline. That version is in the git history before
17 December 2026.

## What's weak

She does not search old chat history by meaning. The chat dialect is
weird enough that fine-tuning would help. I didn't do it: even a small
local 7B would cost more than the API. Not worth it for one group.
