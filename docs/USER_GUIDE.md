# Player Guide

This guide covers installing and playing the local Mafia web game.

## 1. Install and start

From the project folder, create and activate a virtual environment, install the pinned dependencies, then start Flask:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

If PowerShell does not find `python`, use `py` in its place. Open `http://localhost:5000` in a browser on the host computer. Other players on the same network can use the host computer's local IP address and port 5000.

Stop the server with Ctrl+C in the terminal where it is running.

## 2. Create or join a room

1. Enter a display name of up to 24 characters.
2. Choose **Create Room** to host, or enter the five-character room code and choose **Join**.
3. Share the room code with the other players.
4. The host may adjust lobby settings, remove a player, or choose **Fill with bots** for a solo local match.
5. Start once there are at least five player seats. With **Host plays** disabled, the host conducts phases but does not count as a seat.

The app stores the player's reconnect token in that browser's local storage. Refreshing the lobby or game page restores that seat while the server process is still running. Do not share browser storage or developer tools with another player.

## 3. Lobby settings

Only the host can change settings, and settings lock after the match starts.

| Setting | Effect |
| --- | --- |
| Min players | Number of seats required to start; at least five. |
| Max players | Room capacity, up to 16. |
| AFK timeout | Minutes before a disconnected seat is controlled by a bot; 0 disables conversion. |
| Auto phase timers | Automatically advances discussion, voting, and night after their timers. |
| Night, discussion, voting | Time limits in seconds. |
| Host plays | Includes the host as a player. Turn off to make the host a conductor. |
| Secret voting | Hides individual ballots in the public vote result. |
| Role reveal on death | Shows an eliminated player's role in the public dawn/vote report. |
| Random events | Enables the random event draw. Each night has a 35% chance of an enabled event. |
| Suspicion boards | Gives each player a private suspicion slider for other players. |
| Secret objectives | Deals a private objective with the role. |
| Last Will | Lets living players save a message that can be shown after death. |
| Ghost mode | Lets eliminated players keep their chronicle and use the ghost channel. |
| Role stealing | Enables the rare one-night temporary ability theft event. |
| Debug mode | Shows the full hidden state to the host. Use only in a private test room. |
| Event toggles | Select which random events can be drawn. |

Timer values have server-side limits. The discussion timer can move the game into voting; the first vote can also open voting early. The host can resolve night or voting manually at any time during the matching phase.

## 4. Roles and night actions

The host can click **Show Role** to reveal a private role card. It hides again when a new role is dealt.

| Role | Faction | Night action or goal |
| --- | --- | --- |
| Godfather | Mafia | Joins the shared Mafia kill and appears as Not Mafia to the Detective. |
| Mafia | Mafia | Nominates a target for the shared Mafia kill. Mafia cannot kill their own faction. |
| Doctor | Town | Protects one player. A Doctor may self-save once per game and cannot protect the same target on consecutive nights. Protection blocks the Mafia kill and poison death, but not Vampire conversion. |
| Detective | Town | Investigates one player. Godfather returns Not Mafia; Blackout gives no reliable result; Mirror reverses results. |
| Tracker | Town | Learns who a target visited. Fog/Blackout hide tracking details; Masked hides the tracked player's identity; Blood Trail gives a victim clue. |
| Silencer | Town | Silences one living player's day speech. The target may still vote. Repeated targets on consecutive nights are blocked. |
| Citizen | Town | Has no night action; takes part in discussion and voting. |
| Original Vampire | Vampire | Joins the shared Vampire conversion. The Original Vampire must live for the normal Vampire faction win. |
| Vampire | Vampire | Nominates a target for the shared Vampire conversion. Existing Vampires cannot be targeted. |
| Jester | Independent | Wins immediately when eliminated by a day vote. |

At five seats the deck has one Mafia, Doctor, Detective, Tracker, and Citizen. Silencer joins at six seats, Original Vampire at seven, and a second Doctor at eight. At nine or more seats the master deck is used, with Citizens filling extra seats.

Mafia and Vampires see their faction's current nominations. The target with the most nominations is selected; a tie is broken randomly. If Mafia kills a target on the same night Vampires choose to convert them, death takes priority and the target is not converted.

## 5. Match flow

1. **Night:** eligible roles select targets. Bot players submit actions automatically. Players can change a choice until the host or timer resolves the night.
2. **Dawn:** deaths, permitted role reveals, and enabled Last Wills are announced. Private investigation and tracking results appear in the player's journal.
3. **Discussion and voting:** living players coordinate in person or another channel; in-app text chat is reserved for ghosts. A player chooses a vote target and confirms it. Secret voting hides individual ballots from the public result.
4. **Resolution:** ties eliminate nobody. The game checks the faction win conditions and starts the next night if play continues.
5. **Game over:** roles, factions, winners, and objectives are shown. The host can start a rematch; bots are ready automatically and humans use the ready check.

### Win conditions

- **Mafia:** Mafia reaches parity with non-Mafia players while no Vampires remain alive.
- **Town:** no Mafia or Vampire threat remains.
- **Vampire:** all living players are Vampires while the Original Vampire is alive.
- **Jester:** the Jester is eliminated by a day vote.
- **Last survivor:** a single surviving player wins for their faction if the normal checks do not resolve the game first.

## 6. Random events

The host can disable individual events. Chaos selects two compatible minor events. Mirror has lower weight than ordinary events.

| Event | Effect |
| --- | --- |
| Blackout | Detective and Tracker receive no reliable information. |
| Poison Night | A random living player is poisoned and can die on a later night unless protected or cured. |
| Fog Night | Tracker receives no useful clue; Detective still works. |
| Safe Night | One player is secretly safe from the Mafia kill. |
| Blood Trail | The Tracker can learn that someone visited a night victim. |
| Ghost Whisper | Each ghost can send one anonymous message to the living. |
| Masked Night | Tracker learns that someone visited the target but not who. |
| Antidote Night | A previously poisoned player can be cured. |
| Mirror Night | Detective results are reversed. |
| Silent Day | Flavor event only; there is no living-player chat to silence. |
| Marked Player | One player privately sees a notice; the mark expires next night. |
| Chaos Night | Two compatible minor events occur together. |

## 7. Journals, notes, chat, and statistics

- **Journal and chronicle:** private role results and public game events. Ghost Mode keeps the chronicle available after elimination.
- **Last Will:** saved by a living player and included in a death report only when Last Will and the applicable reveal rules allow it.
- **Private Notes:** personal text stored for the duration of the match and included in its database record.
- **Suspicion board:** private per-player estimates; values do not affect engine decisions.
- **Ghost chat:** eliminated players only. A Ghost Whisper is separately anonymous and limited to one per ghost per game when that event is active.
- **Leaderboard and profiles:** completed matches update lifetime wins, losses, role statistics, streaks, and achievements. Match history is available at `/history`; a profile is available at `/profile/<display-name>`.

## 8. Troubleshooting and privacy

- **Port 5000 is busy:** stop the other process using it before starting Mafia.
- **A player cannot restore a seat:** return to the room using the same browser that joined it. A copied player ID alone does not restore a seat.
- **The match disappears after a server restart:** active rooms are held in memory. Completed match records are stored in SQLite.
- **Bots are used for solo testing:** bots play plausible, random actions; they are not designed as strong opponents.
- There are no user accounts. Persistent profiles are identified by display name, so names are not proof of identity across separate matches.
- The host-only debug view intentionally exposes hidden roles and actions. Keep Debug mode off for ordinary games.
