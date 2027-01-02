# Her body in VRChat

The game runs here, on a Windows computer, her mind stays on the host. This program is
only ears, mouth, eyes and legs between them.

- **ears**: the sound of her client and of no other program, cut into phrases. So she
  never hears herself;
- **mouth**: her voice goes into a virtual audio cable, and her client takes the other end
  as its microphone. Above her head stands only what she means to write there, or a phrase
  her voice did not come for;
- **eyes**: the picture of her client's window. All the time, several times a second, two
  models on the video card here tell who is before her, how far off and how her own head is
  held, with no request to anybody. When somebody begins to speak her mind gets the picture
  too. She takes photos with them, and can send one;
- **guise**: what of her avatar can be switched (a hat, a skirt), how large she is, and the
  other avatars she has ever worn. The game tells it over OSCQuery, her mind is told
  each time it changes;
- **standing**: nobody stands still. While she means nothing by it, her body keeps its eyes
  on you, looks aside for a moment, shifts from foot to foot, nods while you speak and moves
  her head with her own words. A voice or a move of her own ends it at once. It does no
  more than that: where to go, whom to face and what to look for she decides;
- **balance**: the game tells how fast her body goes and turns, and this is added up: so she
  knows her place with her eyes shut;
- **where**: with her back to you, or walked off, she still knows where you are. Her mind is
  told of it each time it changes;
- **shows**: emotes, poses and faces, each by its number. She sits and lies in an avatar that
  has [GoGo Loco](https://booth.pm/en/items/3290806), and gets up by herself before she
  walks. For a face the avatar needs a whole number `Mood`: 0 calm, 1 a smile, 2 angry,
  3 afraid, 4 surprised, 5 a smirk. She shows one on purpose, and what she feels shows by
  itself;
- **touch**: in an avatar with the places for it she feels a hand of another on her head,
  face, shoulders, back and hands. `avatar/Touch.cs` gives them to any avatar in Unity, it
  needs `Rays.cs` beside it. The other has to allow avatar interactions in the game;
- **feelers**: in an avatar that has rays she feels the walls round her without touching
  them, so she knows the doorways and goes through them. `avatar/Rays.cs` gives them to any
  avatar in Unity;
- **room**: the log of her client tells in what world she is, who comes and who goes, and in
  what avatar;
- **gaze**: her eyes rest on your face, go aside while she thinks, and blink. Sleepy, her
  lids are heavy; asleep she stands with her eyes shut and her head down;
- **legs**: VRChat's own OSC input, on a port of hers. Her eyes lead them: she knows a
  friend by the plate with the name over somebody, which is yellow for friends, and when the
  name is hidden she does not lose them. So she comes up, keeps by your side and turns to
  you when you speak. The accounts have to be friends, and the
  plates of names have to be shown in her client. A thing she goes up to is found by the
  model in the picture, and how low it stands there tells how far it is. What is in the
  way she jumps over, or goes round. Slowly, running or jumping is hers to say.

Needed: Windows 10 2004 or newer, Python 3.12 or newer with `numpy` and `pillow`, `ssh` to
the host without a password. For her eyes also `onnxruntime-directml` and a video card;
without them she sees only the plates with names.

## Once

1. Make a VRChat account for her. Terms of VRChat (13.2) forbid clients that are not run by
   a person, so this account may be banned. Do not use your own.
   Her eyes: `python -m pip install onnxruntime-directml`, then `python -m vrchat.fetch`
   brings the two models (95 MB) into `vrchat/models/`.
2. Install a virtual audio cable, [VB-CABLE](https://vb-audio.com/Cable/), and restart.
3. On the host: `hermes config set plugins.entries.vanessa.settings.vrchat_port 8790`, then
   restart the gateway.
4. `start-vrchat.cmd` opens her client. Sign in there with her account.
5. Nothing to set in it. All clients on a computer share one set of settings, so the
   program lays hers there while she starts (the cable as an open microphone, OSC on, no
   earmuffs, voices alone and softly, portals that ask first, no hints of the game before
   her eyes), then puts yours back.
6. Give her an avatar or several: she can change to any she has worn once. How far you are
   she tells by the height of your name above her eyes, so yours should be of a usual
   height; her own may be any. She nods and shakes her head in any. She can wave and dance
   only in one with the usual emotes (`VRCEmote`).
7. Put the avatar on again once OSC is on (`Options`, `OSC` in the round menu): the game
   opens its face and eyes only as it loads.

Windows may ask whether to let the game through the firewall. She needs no yes: all of it
stays inside this computer.

## Every time

`start-vrchat.cmd` for her. When its window says that your settings are back, open your own
client with `start-yours.cmd`: Steam takes hers for yours and shows Stop instead of Play.
If yours is open already, leave it so. Both files are for a double click: a program that
keeps its own copy of the registry would start them with the settings of that copy.

Open an invite-only room without music, invite her and bring her client into it by hand.
Wear headphones: without them your microphone gives her own voice back to her. She knows
her words again and does not answer them, but yours under them are lost. Do not minimise her
window, or she sees nothing; it may lie under others.

When nobody speaks she may begin by herself, at first after some ten seconds, and ever
later while you do not take it up. At night she sleeps, and your voice wakes her.

She is told that you are the only one there. Do not let others in: she would take them for
you.
