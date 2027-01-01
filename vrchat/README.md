# Her body in VRChat

The game runs here, on a Windows computer, her mind stays on the host. This program is
only ears, mouth, eyes and legs between them.

- **ears**: the sound of her client and of no other program, cut into phrases. So she
  never hears herself;
- **mouth**: her voice goes into a virtual audio cable, and her client takes the other end
  as its microphone. Her words also stand above her head;
- **eyes**: the picture of her client's window when somebody begins to speak;
- **legs**: VRChat's own OSC input, on a port of hers.

Needed: Windows 10 2004 or newer, Python 3.12 or newer with `numpy` and `pillow`, `ssh` to
the host without a password.

## Once

1. Make a VRChat account for her. Terms of VRChat (13.2) forbid clients that are not run by
   a person, so this account may be banned. Do not use your own.
2. Install a virtual audio cable, [VB-CABLE](https://vb-audio.com/Cable/), and restart.
3. On the host: `hermes config set plugins.entries.vanessa.settings.vrchat_port 8790`, then
   restart the gateway.
4. `start-vrchat.cmd` opens her client beside yours. Sign in there with her account.
5. In her client, once:
   - Microphone is `CABLE Output`, its behaviour is Toggle and it is on when she joins a
     world;
   - OSC is on: Action Menu (`R`), Options, OSC. The log of the game may say it is on
     while it is off;
   - Earmuff Mode is off, or she hears nobody farther than a step away;
   - the sounds of menus, worlds and avatars are at zero, voices are not, the master volume
     is low. It may be very low: she hears it all the same.
6. Give her an avatar with the usual emotes. The `Robot` of a new account has none: she
   walks, turns, jumps and speaks in it, but does not wave.

Windows may ask whether to let the game through the firewall. She needs no yes: all of it
stays inside this computer.

## Every time

Start your own VRChat as always, then `start-vrchat.cmd`. Open an invite-only room without
music, invite her and bring her client into it by hand. Wear headphones, or your
microphone gives her own voice back to her. Do not minimise her window, or she sees
nothing; it may lie under others.

She is told that you are the only one there. Do not let others in: she would take them for
you.
