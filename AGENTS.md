# VanessaAI

Vanessa is a plugin for Hermes Agent. In a Telegram group she follows
the talk as a person does and decides herself when to speak; in an app that talks to
Hermes over its API she answers one to one. All code is in `hermes_plugin/`. Overview and install:
`README.md`. Python style: `.agents/rules/python-clean-code.mdc`.
Layout: `.agents/rules/package-layout.mdc`.

## Runtime

`Hermes gateway → gate → Hermes agent loop → reply clean-up → Telegram`

`Hermes API → Hermes agent loop → the app` (`spinal_cord/api_chat/`)

The goal is fixed: bare Hermes plus one plugin install and everything
works. No Postgres, no Redis, no manual edits of the Hermes config.

Use the native Hermes mechanism first (hooks, settings, `delegate_task`,
`busy_input_mode`). Do not patch Hermes and do not add prohibitions of
your own on top of it without the owner's agreement.

- The code is laid out as a brain: a folder is a region and holds what that region
  does in a person (`docs/brain/index.html` shows it). A prompt lies beside the
  module that reads it. The regions lie in `hermes_plugin/brain/`, and paths like
  `prefrontal/mind.py` start there. `spinal_cord/` stays beside it: it is the way in
  and out. What is no part of a mind stays outside too: `db.py`, `migrations/`, `config/`, `core/`,
  `access/` (who may use which tool), `dashboard/`, `miniapp/`.
- `__init__.py` is the composition root: `shared.py` is what all her chats have
  in common, `spinal_cord/whole.py` puts her brain together once for all channels,
  `spinal_cord/telegram/chat.py` adds the chats with a bot, `spinal_cord/vrchat/setup.py`
  her body in VRChat, `spinal_cord/api_chat/` the chats of an app. Nothing in the shared
  part may need a bot.
- No region but the spinal cord knows of channels (owner's decision, 2027-01-01): the
  brain only thinks, every signal comes and goes through the cord. The nerve of a
  channel makes a `Signal` (`spinal_cord/signal.py`: who, what, alone or among people)
  and a `Body` (`spinal_cord/body.py`: say, show, play, react, sticker, questions), and
  `Vanessa.take` in `spinal_cord/app.py` gives them to her brain. A region takes from
  the cord only `signal`, `body`, `outbox`, `attach` and `reach`. No name of a channel, no
  Hermes event, adapter or bot goes further.
- A new channel is a folder beside `spinal_cord/telegram/` and a line in
  `spinal_cord/places.py`. Her rules (`prefrontal/chat.md`) are the same everywhere; what
  her body can do there comes from its `Place`, in the words of
  `motor_cortex/abilities.md`. An app is not wired so yet: Hermes shows her answer there
  while she writes it, with the thought in it. It keeps `spinal_cord/api_chat/rules.md`
  until the owner redoes it.
- An API turn skips `pre_gateway_dispatch`: no gate, no quick look, and Hermes keeps
  the talk itself. Never rewrite the answer there and never hold its stream:
  `hold_stream` stops the live text of the whole profile, so it is on only when the
  profile has a bot (`platforms.has_telegram`) or a body in VRChat. The settings of `QUIET` in
  `spinal_cord/telegram/setup.py` are for a bot alone, an app lives by what they switch
  off.
- An app names its chats and people by text; `spinal_cord/api_chat/ids.py` gives them numbers
  above every Telegram id. Every nerve numbers groups below zero (`is_group`).
- A set of tools is shown by platform as a whole. Tools that need no bot are in
  `vanessa_memory`, the rest in `vanessa`, and `vanessa_body` only where she has a body.
- VRChat (owner's decision, 2027-01-02: closed rooms alone with the owner, an account of
  her own, no strangers yet) is a channel like any other, `spinal_cord/vrchat/`. The game
  runs on the owner's computer, and `vrchat/` there is ears, mouth, eyes and legs only:
  it thinks nothing, all comes to the host over one line of JSON through SSH. The setting
  `vrchat_port` switches it on.
- Her mind says only what she means: to whom or to what, and in what manner (owner's word,
  2027-01-02). How that is done is her body's, as in a person, so no seconds, degrees or
  steps in `motor_cortex/move_words.py`. A friend is found by the yellow name on the plate
  (`vrchat/people.py`) with no model call. A thing is found by one short question to the
  model about the picture (`occipital/finding.py`), with its thinking off (`Writer.glance`),
  since with it a look took up to 36 seconds; her feet go a stride and she looks again
  (`motor_cortex/reaching.py`); what is not before her she looks for, first where she
  remembers it. The stride itself and a jump over what holds her are
  `vrchat/stride.py`.
- She has a map of the world in her head (owner's decision, 2027-01-02), as a person has:
  `hippocampus/world.py`. Every look names the things and where they stand on the floor in
  the picture, in the same question, and `occipital/depth.py` tells from it how far they
  are. A thing she knows again puts right where it is and where she is herself. Where she
  has walked it is free, where something held her (`held`) it is not, and
  `motor_cortex/route.py` leads her round. The map is in the metres of her own steps, so it
  is the map that is shifted, never her stand. Each world is kept in the table `worlds`;
  when she is back she knows it again by three things that stand as she remembers
  (`hippocampus/recognition.py`). What is gone is believed only after two looks that say
  so, else each slip of the model is news to her.
- All of that is thought on the loop of the gateway, so it has to be quick: till 2027-01-02
  `recognition.py` tried every pair of things and stood the whole host for 20 seconds after a
  look, both bots. Only what she saw last speaks there, and so many ways at most. A thing she
  had only a glimpse of is gone the next day, and one that came on the map twice is one again.
  The log of the game counts her comings in (`vrchat/room.py`): into another room of the same
  world she comes anew, and the map begins anew till she knows it.
- A mirror looks like one more room, and things out of it stood on her map. Where her rays feel
  a wall, what seems to be behind it goes on no map (`Floor.hides`), her eyes are told of the
  wall, and she looks on her other sides before she goes there. Three metres off her rays end
  so far apart that she saw through between them: three in a row on one straight line are one
  wall for her eyes (`Floor.sheer`), not for her feet.
- How her head is held she knows by her own moves and by the floor before her (`vrchat/neck.py`).
  By a tree its branches were taken for a floor, and she stared at the sky; with no floor
  believed each nod left her a little off, and all she saw stood at a wrong place. So a floor
  that says quite another thing is believed when it says the same from a second place.
- What is nowhere round her she looks for farther on, where she has not been
  (`motor_cortex/onward.py`), and only then says that it is not there. Her friend's word for
  a thing may be another than hers (he said «ёлка», on her map it was «ель»): the same look
  that seeks it is asked for its name among those she remembers.
- She told what had not happened (on 2027-01-02: "here it is", "I have run into it"), so she
  is told how far her body has come with a move (`Space.at_it`), not only that it is on.
- She says a word before her body has done the move, as a person does. So she is told what her
  body is not done with yet, and a move that fails comes to her mind by itself
  (`Space.fails`): without that she said "I am hidden" while she still walked, and never took
  it back (2027-01-02).
- She says `put on` and `take off`, never `switch`: by that word she took off the skirt she
  meant to put on. What the author of the avatar calls a part is put in words by
  `vrchat/parts.py`.
- In an avatar with rays (`vrchat/avatar/Rays.cs`) she feels the walls round her, as with a
  lidar: `vrchat/feelers.py` tells it as she moves, `hippocampus/floor.py` keeps what stands
  there apart from what has held her (a ray at her chest goes over a sofa and must not wipe
  it off), and `motor_cortex/footing.py` says what each step would cost. Two rays that end
  within 0.7 m have met one wall. Without rays all goes on as before.
- In an avatar with a skin (`vrchat/avatar/Touch.cs`) she feels another's hand: `vrchat/touch.py`
  tells where it is and whether it strokes her, `cortex/skin.py` keeps it in the one picture of
  what is around her. What she does about it is hers. The game does not tell whose hand it is:
  with one beside her it is theirs, with several it is somebody's.
- She knows her place by what the game tells of her own speed (`vrchat/balance.py`), never by
  the orders she gave: so what she saw keeps its side also after she has walked off
  (`cortex/bearings.py`, `occipital/sight.py`).
- The colours of the plate are others in every world: fog, evening and filters lie on it too,
  and by exact colours she did not see her friend right before her (2027-01-02). So
  `vrchat/people.py` goes by what a plate is like. What her body cannot see must not make
  it run wild: a voice turns her to its side and no further (`vrchat/search.py`), all round
  she looks only when she means to, once.
- Her body sees by itself (owner's word, 2027-01-02: rules of mine about colours left her
  blind, she has to see for real, by ready models). `vrchat/watch.py` and `vrchat/sight.py` look several
  times a second with two models on the video card, no request to anybody: `figures.py` finds people,
  `depth.py` tells the metres of every dot and, by the floor before her, how her head is
  held, which the game does not tell. `reading.py` reads the names over the heads, by who is in
  the room: in every recorded picture with her friend it found him, in none without; the
  colours of the plate (`people.py`) are only for a computer without that model. A name over somebody is a friend; with the name hidden
  it is still they, where she had them a moment ago; a figure with no name is nobody she
  knows (posters, mirrors), and alone in a room she believes no name at all. A yellow
  picture on a wall is no plate (on 2027-01-02 she went to one and took it for her friend): a
  plate is wide and nearly all ground. Somebody close with no name in sight makes her look up. Under a name she looks
  closer, at full size: seven metres off a person was too small for the model, and palms behind
  drowned the name (2027-01-02, she went round and round with her friend plain before her). One
  look that misses them is no reason to stop. On the card in
  the processor the same models gave wrong numbers, so it has to be the strong one. A model
  of things (D-FINE) finds nothing on a card and is not used: her mind names the things. The
  walls are left to her rays, which are exact.
- When the picture before her changes, she is told which of the two has moved
  (`cortex/beside.py`): on 2027-01-02 she turned herself, was not told so, and took it that
  the other had run off. So near that the name is above her sight, her body goes by memory
  and does not spin round to look for them.
- The line to her body may be thin, both ways. Voices go packed, hers and theirs, by one file
  for both ends (`spinal_cord/vrchat/packing.py`, it may need nothing of Hermes), and no more
  than two seconds of hers are on the way at once: what she means her body to do goes by the
  same line. Without that one order came a minute late.
- A portal leads among strangers, and she goes through one by merely walking into it (it
  happened in a check, 2027-01-02): `vrchat/client.py` makes portals ask first.
- What her body tells by itself runs in the scope of the profile (`link.py`), or her looks
  get no key of her model. A short phrase is heard in the language of the talk
  (`temporal/tongue.py`).
- A room where people hear each other (`reach.is_heard`, numbered far below zero) is a live
  talk, nobody waits half a minute there: the quick look is the answer itself
  (`basal_ganglia/live.md`), and her turn comes after it only with `MORE`. Nothing there waits
  for a whole (owner's word, 2027-01-02: she answered too slowly): a phrase is transcribed
  while it is spoken (`spinal_cord/vrchat/ears.py`), her model does no thinking of its own and
  its answer is read as it is written (`cortex/live.py`), and each sentence goes to her voice
  as soon as it is there (`broca/flow.py`, `broca/talking.py`). A reflex and a
  plan move the same legs: `motor_cortex/moves.py` reads one move in words, from the look
  and from the tool.
- What goes on around her is one picture for all of her (owner's decision, 2027-01-02): no
  behaviour is written in code for it, she is given the whole scene and decides herself.
  `cortex/space.py` holds it: the place, who is there, came or left (`cortex/others.py`),
  where the other is, also behind her back, what she sees and saw on each side
  (`occipital/sight.py`), what her own body has just done. Every region takes it from
  there at the moment it thinks: the quick look, her turn, her voice, her own thoughts, and
  in one line her other chats. If she does something odd there, look first for what she
  was not told.
- There her body does by itself only what a body does without a thought:
  `vrchat/standing.py` fidgets and keeps the eyes on the one before her, `vrchat/gaze.py`
  moves her eyes and lids, with no model call. To turn back, to look for somebody or to step
  away is hers. Her body tells what it knows: `vrchat/where.py` where the other is,
  `vrchat/room.py` who is in the room, by the log of the game. Her mind tells it one thing,
  how awake she is: it stands on her face. Her body tells which gestures the avatar can
  show, and her mind knows of no other.
- She sits, lies and smiles by numbers of the avatar (`vrchat/shows.py`): the poses are GoGo
  Loco's, the faces are our own parameter `Mood`, since those of the fingers OSC cannot move.
  Nobody walks sitting: her body gets up by itself. What the author of her avatar made is
  not touched, only added to (owner's word, 2027-01-02).
- A face comes two ways, as in a person: a smile on purpose is a move she means (`DO smile`),
  a feeling shows by itself, past her will (`amygdala/face.py`, from the `FELT` line, whatever
  chat stirred it). The line begins with the word of a basic feeling when it is one; a good
  one with no such word is joy, a bad one shows nothing. The stronger, the longer, and a
  strong one shows through a face she means.
- What she says aloud is not written above her head (owner's word, 2027-01-02): she writes
  there only what she means to (`write`), and a phrase that got no voice. Her clothes, size
  and avatar are what her body tells of itself (`vrchat/guise.py`, `Place.things`,
  `Place.avatars`); a photo is what her eyes see, and lies in her private chat with the owner
  (`Album.take`). Without VR the game takes no sitting, no hands and no camera of its own over
  OSC (tried, 2027-01-02).
- Silence
  beside somebody presses in seconds (`hypothalamus/company.py`), longer each time nobody
  takes it up, and she may then say or do something by the same quick look
  (`basal_ganglia/quiet.md`). `spinal_cord/vrchat/company.py` knows whose word it is: a
  pause inside a thought does not cut it in two, and a line of hers is dropped when they
  have gone on meanwhile.
- Whoever speaks over her for half a second makes her fall silent (owner's word, 2027-01-02),
  and that is a reflex of her body, as in a person: `vrchat/ears.py` and `vrchat/speaking.py`
  do it with no model call and no way to the host and back. A short "yeah" does not stop her.
  Her body tells how far she has come, the model stops writing too, and the talk keeps only
  what was heard, with a dash where she broke off (`spinal_cord/vrchat/mouth.py`,
  `utterance.py`). She is told what was left unsaid (`cortex/aloud.py`); to come back to it or
  not is hers. A new `SAY` of hers breaks off the old one as well. So nobody else writes her
  words of such a room into the journal (`is_heard`).
- Her own voice comes back through the microphone of whoever has no headphones, and must not
  cut her short. `vrchat/echo.py` knows it by its sound, as the brain does by its copy of what
  it has the mouth say: it learns how late and how loud it comes back. What slips through is
  known by its words (`temporal/own_voice.py`), a word or two only when she could hear herself
  just then. `_OVER` in `vrchat/echo.py` is a bargain: lower, and bad speakers cut her short;
  higher, and she is slow to fall silent.
- When no voice comes, she is told so, and her owner gets one message (`alarm.py`): on
  2027-01-02 the credits were spent, and she went on talking without a sound.
- How she is comes to her as a word, and as nothing while she is well
  (`hypothalamus/tiredness.py`). Told as a story with hours ("you have just been woken") it
  came back as the answer, from two bots at once (seen live, 2027-01-02). The same goes for
  any other state of hers: give what it changes, not a text to retell.
- The API of a gateway with several profiles is opened by the main one alone, so
  the background jobs of the others start at their first turn (`Heart.wake`).
- Hermes modules exist only in a running Hermes. Import them inside
  functions; only the light ones already used that way
  (`hermes_constants`, `hermes_yaml`, `hermes_cli.config`,
  `gateway.session_context`) stay at module level.
- Imports inside the plugin are relative: Hermes loads it under its own
  package name.
- The gateway may run several profiles. Process environment is then not
  read for a profile and background jobs need `brainstem/scope.py`.
- No code decides for her whether to answer: the gate records messages
  and keeps the owner-only private chat and a fuse against two bots
  answering each other forever (`thalamus/`,
  `basal_ganglia/`). Attention is limited, as in a person (owner's decision,
  2027-01-01, `thalamus/attention.py`): a group message gets her look only if it
  catches her, a call always does, and what she missed stays unread and comes to
  her mind later. A message that catches her, a tag
  or a reply to her too, first gets her quick look (`basal_ganglia/look.py`,
  her model with no tools: speak, react or pass, with a word of her own
  before the work if she likes), because in a full
  agent turn the model answers nearly everything and a tag is not always
  a call (owner's decisions, 2026-12-19). Do not bring back reply
  rules or a separate classifier without the owner's agreement. The one
  exception is the owner's: in `on_call_chats` only a message with her
  name, a tag or a reply to her and the 4 messages after her own words get
  the look (`thalamus/call.py`, 2026-12-24).
- While she works the look only decides and never writes to the chat (owner's
  decision, 2026-12-24): it does not know what the work has come to, and every third
  line of it was made up; more facts in it made that worse. `work.noted` marks the
  message instead, and the running turn answers it with `vanessa_meanwhile`.
- How awake she is and in what mood is one state, `brainstem/tone.py`, as the
  brainstem sets the gain of the whole cortex: it changes how much reaches her and
  what comes to her mind, and decides nothing. `cortex/inside.py` makes it, the
  mood from `amygdala/mood.py`; everything else gets it as a value.
- A turn has two steps, as in a person (owner's decision, 2027-01-01). First
  what comes by itself: the quick look in a group, `amygdala/stir.py` in private, one
  short call with no tools. Then her turn, and its answer is the work of the
  prefrontal cortex: DOING, MEAN TO, WAITING FOR, DONE, then SAY. Feelings, outcomes and
  the choice to speak are not its business, it only gets them ready.
- Thinking and speech are two steps, as in a person (owner's decision, 2027-01-01). Her
  cortex writes under SAY what she wants to say, and `broca/speech.py` finds the words in
  a short call of its own: it sees the talk, her feelings and the point, never the work.
  Every text of hers for a chat goes through it, a tool's and a voice note's too. Two do
  not: the line of her quick look, a reflex, and the result of a scheduled task, which
  Hermes sends itself. Her words may tell a fact otherwise than the point did, the owner
  wants no check of that. Files and pictures go beside the words, from the point alone.
- A turn cut off by a restart stands in Hermes' queue and holds all that came after it,
  while her quick look goes on talking there. `brainstem/standstill.py` tells the owner in
  private and the look; the way out is Hermes' own `/discard` in that chat.
- The model writes her thought in Russian too: `core/side_lines.py` has to know «хорошее»
  as well as «хорошо», and that «ничего, уже закрыто» is nothing.
- A turn whose last request failed has no thought: `spinal_cord/notices.py` knows it by
  Hermes' hooks and lets its notice go out as it is. Given to her voice, it came back as
  a made up answer that said the thing was done (seen live).
- No example words in `broca/aloud.md`: with «ну» and «короче» in it half of her lines began
  so, and with five tags named nearly each had one.
- Rules of how she talks stand in `broca/*.md` and in the part `# Voice` of
  `prefrontal/persona.md`; her cortex is given neither.
- The thought never goes to the chat, also when no words came. Every text of hers
  passes `prefrontal/thought.py` `read` before anything else; `on_reply` must never
  return an empty string, or Hermes sends the text as the model wrote it.
- Every intention is an item of its own, as in a person: it stays till it is done or
  given up, and only what changed changes. `hippocampus/intentions.py` keeps them (DOING,
  one per chat, MEAN TO and WAITING FOR), `prefrontal/mind.py` holds them while she
  thinks. An answer, or a message she sends by herself (`prefrontal/mind_notes.py`),
  changes only what it names: a new line adds, `#12` in front changes that item, only
  DONE removes. The same thing in other words is the item she has. Unused, an item fades,
  and to be shown it is no use.
  A line about one half of an item leaves it whole: on 2027-01-02 "the Rat" wiped off "the
  Rat, then the cards against the table", and that work was told as done.
  One may have its WHEN: at that moment a thought comes with it, once, and what she
  does about it is hers. Chat 0 holds what she means to do for herself. Any talk also
  shows two of what she means to do in other chats,
  first what concerns the one who writes.
- Who may do what is settled before the brain (owner's decision, 2027-01-01): what she
  means, feels or remembers carries no mark of rights.
- Her past answers come back
  into the history as she thought them (`hippocampus/answers.py`): the model keeps the
  shape it sees there, and without it loses it. Her words for them are in the chat log.
- A turn ends with her words and nothing runs after it. LEFT in the thought names what
  she goes on with, and `prefrontal/onward.py` puts the next turn behind this one.
  Nothing in code limits it: she is told how many turns in a row nobody has written.
  A silent answer starts nothing. LEFT is a promise, so it is also an intention of its
  own till DONE: on 2027-01-02 half of what Homunculus had promised was gone with the
  first turn that ended in a question.
- What she means to do for people and gave no WHEN does not let go of her, as in a person
  (owner's word, 2027-01-02: nothing hardcoded, they are to be like people): it comes to
  her as a thought as soon as her hands are free (`rings`, `Mind.promised`), and the thought
  decides whether it pulls her. It pulls her back into that talk (`cingulate/back.py`), not
  into a turn apart: there people see that she types, and the same work is not done twice at
  once (seen live right after a restart; Hermes knows the talk then, `Outbox.way`). Until
  then such a thing lay in the draw with old talks and notes, and she said "I am at it" with
  nothing behind it. What she means to do for herself still comes with boredom alone.
- What is written to her in the middle of her work gets to her at once, with a picture too.
  Hermes lets only a plain text in there, so a picture goes as its file, which she opens with
  her tool, and one sent before it goes in words (`Album.tell`). On 2027-01-02 somebody
  else's picture was put to a plain text, and it got its answer 27 minutes later.
- Nothing of her work is seen before its end. Rules in the prompt did not make her write
  earlier; the end of every request does, it says what the chat has seen of her last,
  how long ago and who is left not knowing, in a group too (`hypothalamus/waiting.py`). With
  the minutes alone the live model did not think of writing; with the one who waits named it
  did, but its work was over by then, so whether it writes in the middle is not seen yet. No
  number in code says when it is time to write a word.
- A region does for her what it does in a person, and the map says it once for both
  (owner's decision, 2027-01-01): a difference is closed in the code, not described.
- Feelings come by themselves: the first step ends with a `FELT` line and a `CAME OUT`
  line (better or worse than she expected), each with its strength from 1 to 5, and
  `amygdala/feelings.py` and `accumbens/outcomes.py` keep them with the words they came
  from. `Inside.stir` must run before anything else reads such an answer, or these lines
  and `REMINDS` go to the chat.
- What came out teaches her. `basal_ganglia/deeds.py` ties a `CAME OUT` or a reaction to
  a deed of hers (joined in, answered, wrote first, a sticker, a picture), and
  `basal_ganglia/habits.py` learns by the error of what she is used to how that deed
  draws her, everywhere and in this chat. It changes attention, one short block of her
  prompt and where her thoughts go, and forbids nothing. Silence teaches nothing.
- `amygdala/attitude.py` keeps what she feels for each person, learned from `FELT` and
  from their reactions, the first impression most. It stands on the card beside her
  portrait, makes them harder to miss and decides whom she misses
  (`cingulate/missed.py`). It carries no rights. What she brought with her is not laid on
  them (`Before`): her mood, her being spent, a slip of her own. Two accounts of one person
  share it (`temporal/people/accounts.py`), she joins them herself in the night.
- The same thing again stirs only what it adds to what is still on
  (`hippocampus/novelty.py`), and what she has just thought of over and over draws her
  less (`cingulate/wandering.py`). Without that one lost game was felt seven times.
- What she did by herself is felt at once: the end of her own turn keeps what came of it
  (`cingulate/stream.py`), and the next beat brings it as a thought that only feels and
  starts no turn. Any thought may leave `FELT` and `CAME OUT`, of nobody (chat 0). The
  night is told what she did.
- Her slips are the cingulate's (`cingulate/slips.py`): the first step may name one
  (`SLIPPED`), and she sees it until she has spoken in that chat again. Her words of the
  last day come to her wandering mind, more in a low mood (`cingulate/own_words.py`).
- She hears before she feels: a voice message that caught her (her owner's in private
  always) is transcribed before her look or stir (`temporal/hearing.py`,
  `thalamus/senses.py`), once, by Hermes' own transcription
  (`spinal_cord/telegram/voice.py`). The journal keeps `[voice message] <words>`; one she
  did not play keeps the placeholder. A photo that caught her is described then too.
- Old talk that comes back by itself keeps the gist: fewer and shorter lines with age,
  slower when the talk left a strong trace (`hippocampus/gist.py`). Looking on purpose
  stays whole.
- Her own voice note is sent by her body, as a picture is (`broca/voice_notes.py`), not by
  Hermes: `transform_tool_result` takes the file out of the tool's result. So the journal
  has its words and its id, she knows later what she said aloud, and a reaction or an
  answer to it finds them. One that did not go is left to Hermes. A voice note alone may
  be the whole answer.
- REMINDS asks for what goes with a message, not for what she remembers: the live model
  took the second literally and named nothing, so nothing could come back. Memories come
  after the first step, so a line of her quick look cannot say whether she remembers.
  The model joins two words of a label (`CAME_OUT`): a label not recognised goes to the
  chat, so every reader of labels must take that form too. An old talk
  tells how many days ago it was, or she takes it for today's. A feeling named neither
  good nor bad takes the sign of what came out at that moment.
- A stronger trace lasts longer (`hippocampus/fading.py`, `trace_store.py`): a live one
  is over in one to seventeen hours, a stronger one comes back with its person for days
  or months, and by her words as a moment. In sleep the strongest of the day play back
  (`hippocampus/replay.py`). What is before her eyes is picked in one place, so nothing
  is told twice; `temporal/elsewhere.py` is the same for her other chats, which she keeps
  by what they mean to her.
- Notes fade unused and grow strong by use (`hippocampus/forgetting.py`), in a turn
  only. A forgotten one stops coming by itself, looking on purpose still finds it.
- A reaction to a message of hers is an outcome, read from the journal
  (`hippocampus/reactions.py`): no model call, no second copy. Her answers in a talk have
  no id in the journal, Hermes's index of sent messages tells they are hers.
- No verdict on her message of her own: it is answered, whenever that happens, or not
  yet.
- A message brings back what it is connected with, and no RAG does it (owner's decision,
  2027-01-01): in the same first step she names under `REMINDS` what it reminds her of,
  and `hippocampus/recall.py` finds people, notes and old talk by these words and the
  words of the message. No model call of its own. Words meet by their stems
  (`hippocampus/stems.py`), never by a prefix. Old talk comes by her words alone, from
  the FTS5 index of the journal (`db_index.py`); without FTS5 it is not searched.
- No diary (owner's decision, 2027-01-01): what stays of a day is the final answer of
  the night, as in sleep. `hippocampus/days.py` keeps it; on her mind is only what the
  last night wrote anew, older days come back by association.
- There is no free time as a session (owner's decision, 2027-01-01). Awake, thoughts
  come to her by themselves (`hypothalamus/boredom.py`, `cingulate/wandering.py`), and
  they take the same two steps as a message: one short call, then her turn if the thought
  pulls her. She sleeps by two processes (`hypothalamus/rhythm.py`): the pressure of
  sleep and an inner clock that her people set (`entrain.py`).
- A turn reads all the talk since her last one (`temporal/talk.py`), a quick look
  only the last messages.
- Hermes cuts a plugin's context block over `hooks.output_spill.max_chars` to
  its first and last 500 characters without a warning. `brainstem/bootstrap.py` raises
  the limit; keep the block short anyway, it stays in the history.
- Hermes keeps in the history what `transform_llm_output` returns, and that is
  only the last block of an answer sent in parts. `hippocampus/answers.py` keeps the whole
  text and puts it back into every request; whatever reads her past answers
  must take them from there or from the journal.
- The mini app shows each bot its own brain: `miniapp/scan/` reads it from the databases,
  read only and with no model call, `/app/brain` gives it out. A new region or a new kind
  of trace gets its block there and its words in `dashboard/web/app-words.js`. The page
  and `docs/brain/index.html` draw with the same `dashboard/web/brain3d.js` and `mesh.js`.
  One page is different bots: its words say neither he nor she.
- `gateway.adapters` holds only the main profile's bots; take the bot of a
  chat with `adapter_for` (`spinal_cord/gateway.py`).

The version is 5.<number of commits>. Nobody writes it by hand: `self_deploy.sh`
counts it and puts it into the installed copy, in the repository it stays `5.0`.

A change of the database is a new file in `hermes_plugin/migrations/`
(`v006_what.py`, next number, `upgrade(connection)`); a released one is never
edited. It runs once at the start (`PRAGMA user_version`), so no `executescript`
or commit inside. To roll the plugin back: stop the gateway, remove
`data.db-wal` and `data.db-shm`, put `data.db.v<N>` back as `data.db`; what was
written since is lost.

Data is SQLite in the Hermes plugin data folder. No RAG, no vector
store, no embedding model: they use too much RAM.

This repository is public. No tokens, chat IDs, work projects, internal
addresses or chat history. Work rules live in the file named by the
`work_rules` setting, on the host only.

## Python modules

Keep Python modules under 150–200 lines by splitting logic into separate
files. Do not pack statements onto one line, stuff huge strings, disable
the CI check, or add paths to the allowlist to “fix” length.

Functions are default; modules are namespaces. Use a class when there is
mutable state / lifecycle, or a composition/DI boundary. Do not unpack an
existing context/DTO into kwargs for a sibling that rebuilds it — pass
the object. Details: `.agents/rules/python-clean-code.mdc`.

## Commands

Python 3.12, Poetry 2.1.1. CI: file-length check, then `ruff check`.
Why those Ruff families: `docs/linting.md`. There are no tests at the
moment: the test setup is being redone.

```bash
bash scripts/check_python_file_length.sh
poetry run ruff check .
```
