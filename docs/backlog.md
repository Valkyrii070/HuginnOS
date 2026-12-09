# Backlog

This is the list of things to fix, in plain English. Work is picked from here and handed out as tasks, one app at a
time.

- **Number (#):** each item keeps its number for good, even after it is done, so it can be referred to as "item 3".
- **Status:** one of **open** (not started), **in progress** (a task is working on it), **done** (fixed, and the
  change is named), or **blocked** (stuck, with the reason written next to it).
- **How I'll know it works:** what you should be able to see or do once the item is fixed. An item is only done when
  this is true.

## Clips

| # | What's wrong (plain English) | How I'll know it works | Status |
|---|---|---|---|
| 1 | Only one video project at a time. Starting a new video wipes the timeline, so I can't keep last week's edit or an intro template. | I can open a second project without losing the first. | done (17bbfdb, 5af353e, 8ee9c6d). A window test with real clicks and keys (2026-12-08) found and fixed two bugs: a title's words were lost if you switched project straight away, and after making a project every shortcut did nothing until you clicked. Switching right after an edit, mid-drag or while playing now loses nothing; no "Save changes?" question is needed. Tested offscreen only; real-world UI testing pending. |
| 2 | Music ducks under game sound. With gameplay audio on, the music stays turned down for the whole video. | Music only ducks under voiceover, not under game sound. | done (88ac895) |
| 3 | Frame rate trap. New projects always start at 30 fps, so 60 fps gameplay exports at 30 if I forget to change it. | A fresh project takes its frame rate from the first clip I import. | done (4b71a34) |
| 4 | Long recordings need extra steps. For a recording over one hour, only the first hour goes in and I have to drag the end out. | Importing a 2-hour recording brings the whole thing onto the timeline. | done (448f679). Tested with a synthetic 2-hour file only; real large recordings (e.g. 30 GB) are untested. |
| 5 | 1440p export. Project and export sizes now include 1440p (commit aa9e036). | 1440p is offered as a project size and an export size. | done |
| 14 | Clips can crash when I edit while a video is playing (1 of 3 test runs on unchanged huginn-os 54016b8; not caused by item 2). A crash while closing was also seen once and couldn't be repeated. Unsaved edits could be lost. | Editing during playback never crashes Clips across repeated test runs. | done (68728b6). Fix verified by automated stress tests (0 crashes in 20+ runs) and audio confirmed working via WSL. Real-hardware UI testing pending — test bench currently unavailable. The one-off crash while closing Clips is separate, unexplained, and not fixed by this change. |
| 15 | Save Frame while a video is playing might crash Clips the same way item 14 did (suspected from the item 14 investigation; not tested). | Using Save Frame during playback never crashes Clips across repeated test runs. | done (954a1df, test only; no Clips change needed). 0 crashes in 14 runs on the test computer (over 2,800 frames saved while playing, with edits). Real-hardware UI testing pending. |
| 23 | Clips titles are stuck in the Inter font, with only 6 colours, and the outline the code supports has no switch. | A title's panel lets me pick any installed font, any colour, and an outline with thickness and colour; the preview and the exported video match. | done (6f16321). Tested by automated checks offscreen (40 checks); not in a visible window or a real encoded export. Inter isn't installed on the test computer, so only the fall-back font path ran there. |

## Easel

| # | What's wrong (plain English) | How I'll know it works | Status |
|---|---|---|---|
| 6 | No one-click subject cut-out. Cutting out my character for a thumbnail means painting over it by hand. | Select Subject works for clean single subjects on plain backgrounds (tested: Keanu, Skyrim logo, single figures). For groups, overlapping figures, and busy backgrounds it needs manual cleanup, and sometimes fails entirely. Quick Selection and Refine Edge remain the tools for those cases. | done (a8997da) |
| 12 | Layer styles may have drifted. Easel's check that shadow, glow, outlines, colour overlay and inner shadow still come out exactly as before fails on the test computer. It passed when written, on a newer Ubuntu, so the cause may be the test computer's older libraries rather than Easel. | Easel's layer-style check passes, or we confirm the difference comes only from the older test computer. | done (no code change, 2026-12-08). Easel didn't drift: on the test computer, today's Easel and the older Easel that made the stored answers draw the same pictures pixel for pixel. The check also fails at the commit that added it. The test computer (Ubuntu 24.04, no OpenCV in its Python) differs from the newer Ubuntu where it passed. The check itself was left unchanged. Decision (2026-12-08): the check stays strict; the test computer's missing OpenCV is noted in AGENTS.md §9. |
| 13 | Select Subject model is the smallest, lightest version and struggles with groups, overlapping figures, and busy backgrounds. Reaching Photoshop quality means a larger model (different architecture, bigger download, slower). | A larger, better model can handle group shots and busy backgrounds at least as cleanly as Photoshop for thumbnails. | open (long-term). Plan written 2026-12-08, no code yet: keep today's model as **Fast** and test an optional **Detailed** model (full U²-Net and IS-Net first; BiRefNet Lite as a stronger but heavier option), downloaded only on request so Fast keeps working offline. Easel also keeps only the single biggest piece of what the model finds, so a group can lose people whatever the model; that needs fixing too. Speeds and sizes in the plan are published figures, not measured here (the test computer lacks OpenCV). Decision (2026-12-08): the Detailed model waits; the group-shot fix comes first. Group-shot fix done (267c5d1): a box round a group now keeps everyone the model finds, not just the biggest one; a click still picks one person; specks are still dropped. Tested with drawn figures and a stand-in for the model (needs OpenCV, run in a separate test setup); the real model on real group photos is untested. |

## Tempo

| # | What's wrong (plain English) | How I'll know it works | Status |
|---|---|---|---|
| 7 | Tempo loses unsaved work. Closing the audio editor throws away edits without asking. | Closing Tempo with unsaved changes asks me first, and a backup exists. | done (77fa66b) |
| 22 | Tempo's sound editor checked against Audacity (normalising, noise removal, cutting breaths, EQ). It had no noise gate, so breaths and room noise between words had to be cut by hand. | Clean Up has a Noise Gate that turns down everything quieter than a level, leaving speech untouched. | done (050e7c6). Tested with generated sound only (17 checks), not a real recording. Audit found no bugs; gaps left: a graphic EQ (largest), EQ presets, a choice of filter steepness, treble fixed at 6 kHz, loudness per side. |

## Office (Writer, Sheets, Slides)

My partner's track. Lower priority for now.

| # | What's wrong (plain English) | How I'll know it works | Status |
|---|---|---|---|
| 8 | Writer loses rich edits on .md and .txt files. A comment or footnote added to a markdown file is silently thrown away at the next autosave. | Rich edits to .md and .txt files either survive, or I'm told before they're lost. | done (419268a) |
| 9 | Track Changes misses deletions when using Replace. Rejecting the change leaves a gap, because the original text is gone. | With Track Changes on, using Replace and then rejecting the change brings back the original text. | done (2dcf2c0). Replace and Replace All now keep the old words struck through with the new words after them; rejecting brings the original back, accepting keeps the new text, undo and redo still work. Built on Muse model muse-wonder-1.0 (muse-wonder-full-1.0 refused: no access). Tested by automated checks only (17 checks, offscreen); typing with Track Changes on was re-checked and is unchanged. Not yet tried by hand in a real window, or opened in Word with its tracked changes. |
| 10 | Opening a .docx, .xlsx or .pptx file makes a copy and never updates the original. Saving makes "Report 2.docx", "Report 3.docx" and so on, and edits to the original look lost. | Opening, editing and saving a real Office file updates it in place, or tells me clearly where my edits went. | done (90f775b). Built on Muse model muse-wonder-1.0, not the requested muse-wonder-full-1.0 (not offered when the build started). Tested by automated checks only; real Microsoft Office or LibreOffice opening the saved files is untested. Closed (2026-12-08): kept as built on muse-wonder-1.0; no rebuild. |
| 20 | Writer tables lose their column widths. Adding a row (or deleting one, merging, splitting or shading the header) snaps every column back to equal width. | Table actions keep the column widths I set; adding or removing a column keeps the others in proportion. | done (5b19c57). Tested by automated checks only (31 table checks, offscreen); not yet tried by hand in a real window. |
| 21 | Sheets: cutting cells and pasting them elsewhere doesn't update formulas that pointed at them, or the ones inside what was moved. | Cut and paste moves references as Excel does: formulas follow the moved cells, references to overwritten cells show #REF!, one undo puts it all back, and copy and paste is unchanged. | done (ee34b9c). Tested by automated checks only (21 checks, offscreen). Not covered: named ranges and conditional-formatting rules aren't moved with the cells, and empty cells in the cut don't clear the cells they land on (as before). |
| 24 | Sheets: =MROUND(5,2) gives 4; Excel gives 6. | Halfway values round away from zero as in Excel. | done (5e273dc). Also fixed the same halfway rounding in DOLLAR, SECOND, and how numbers and times are shown in cells (e.g. 0.125 shown to 2 places is 0.13). Tested by automated checks only. |
| 25 | Sheets: dragging down day-first dates such as 05/01/2024 jumps a month at a time instead of a day. | Day-first dates fill one day at a time; a monthly series (01/01, 01/02…) still fills by month; US dates are unchanged. | done (5e273dc). Filled dates are written without leading zeros (6/1/2024, not 06/01/2024). Tested by automated checks only. |
| 26 | Writer: deleting a comment or footnote and pressing Ctrl+Z brings back the highlight or number, but the comment's or footnote's words are gone for good. | Undo brings back a deleted comment (words, author, time, replies) or footnote; redo deletes it again; it's saved after undo. | done (9d9bc79). Tested by automated checks only (47 checks, offscreen); not clicked in a real window. |

## Shared (all apps)

| # | What's wrong (plain English) | How I'll know it works | Status |
|---|---|---|---|
| 11 | Some text boxes have no name for screen readers. The shared text-box pieces every app uses leave 35 controls unnamed, so the accessibility check fails for every app, not because of any one app's change. | The accessibility check passes with no unnamed controls. | done (a579d3f) |

## Desktop (compositor) and daily apps

Found by the read-only audits of 2026-12-08 (compositor: wave 16; Files, Calendar, Mail, Notes, Music: wave 17). These are ARCHITECT work: the compositor, and backends inside `apps/huginn_app.py`.

| # | What's wrong (plain English) | How I'll know it works | Status |
|---|---|---|---|
| 27 | Security holes in the compositor: any app, sandboxed ones too, can silently capture the screen, read the clipboard or type keystrokes; a window already being shared keeps streaming while the screen is locked; three-finger swipes still work on the lock screen and can give an app keyboard focus behind it. | Only trusted parts of Huginn (the shell, the screen-sharing portal, the on-screen keyboard) can capture, read the clipboard or type; nothing streams and no gesture works while locked. | done in the sources (84bbb93), **not yet on installed machines**. Gestures, the Overview, spaces, focus changes and the window, space and paste requests on the compositor's bus are refused while locked. A shared window's stream holds its last picture while locked. Clipboard-without-a-window, typing (virtual keyboard, input method) and screen capture are only for Huginn's own programs, the screen-sharing portal, the on-screen keyboard (squeekboard), fcitx5, and wl-copy/wl-paste that Huginn starts; sandboxed apps never. Third-party tools such as wtype, cliphist or wayvnc no longer get these. Checked by the compositor's lint (clippy, no new warnings) and unit tests (29 pass, 6 new), built with a private toolchain in WSL; never run. **The ready-built compositor in prebuilt/ is now stale**: installed machines keep the old compositor, and 3 CI suites fail one check each ("ready-built compositor matches these sources"), until it is rebuilt on the build host. |
| 28 | Notes: search only looks at each note's title and first few words, so a word further down a note isn't found. | Searching finds a word anywhere in a note. | done (7b5a222). Search looks through the whole of every note, in any capitals, including unsaved typing in the open note; results still show the title and a preview. Tested offscreen in WSL (a new test that fails on the old code; 500 notes searched 20 times in 0.14 s); not in a visible window. |
| 29 | Music: albums with the same name by different artists (two "Greatest Hits") show as one album. | Each artist's album shows on its own. | done (02ac262). Albums are grouped by album artist (or the track artist when there is none), so two "Greatest Hits" show separately; a compilation stays one album (its album artist, or Various Artists for tracks tagged as a compilation). Older saved music details are refreshed to pick up album artists. Tested offscreen in WSL (a new test that fails on the old code, and two generated MP3s with real tags); nothing played. |
| 34 | A compositor crash logs me out and every open app is lost (found by the compositor audit: no crash recovery). | One misbehaving app can't take the whole desktop down. | in progress (2026-12-09, Claude) |
| 36 | Calendar never warns me before a meeting. | A notification appears 5–10 minutes before an event. | in progress (2026-12-09, Codex) |
| 37 | Mail search only covers the newest messages kept on this computer, so an older receipt can't be found. | Searching finds older mail too, from a full local index or from the server. | open |

## Found on the test machine (2026-12-09)

Bugs the human found running Huginn OS on the physical test bench.

| # | What's wrong (plain English) | How I'll know it works | Status |
|---|---|---|---|
| 30 | Bifrost never connects to the phone; it never shows any results. | The phone is found, connects, and its results show. | done in part (089dbdd, 6051f1d); the cause on the test machine is not confirmed. Bifrost now announces itself and looks for phones through Avahi (mDNS), which newer KDE Connect phone apps use; sends its greeting to each network as well as to everyone; hears phones over IPv6 too; and keeps running when another program holds its discovery port (before, it quit, so the list stayed empty). Failures are now written to its log. Tested with a simulated phone in WSL (encrypted connection, 3 cases; Phone 110/0, Devices 75/0); no real phone. If the phone still doesn't show: check what holds UDP 1716 (ss -lunp), that org.huginn.Phone runs, `avahi-browse -rt _kdeconnect._udp`, the phone app's local-network permission, and whether the Wi-Fi isolates devices. |
| 31 | Pressing "Finish Now" after an update breaks the updater and the computer goes round an update loop. | Finish Now completes the update once, and the next check says it's up to date. | done (0d181bb). Likely cause: the updater recorded the new version before taking down its "ready for the next start-up" mark, so an update stopped in between was put in again at every start-up, losing Go Back's copy. Now the version is recorded last, an interrupted update is never retried by itself at start-up (Software Update offers Try Again), a version already in place is just finished off, and two updater runs can't overlap. Tested with simulated systems in WSL (4 Finish Now cases, which fail on the old code; osupdate 97/97; all-app smoke 59/59), not with a real update, a VM or the test machine, so the exact trigger seen there isn't confirmed. A machine already stuck in the loop must first take this update. Then (3a8a03b, asked for 2026-12-09) the buttons became **Restart Now** and **Restart Later**: Restart Later leaves the update for the next start-up and no longer puts it in on the running desktop; Try Again, shown only when a start-up failed to put it in, still does. Tested offscreen (Settings test 22/22). |
| 32 | After a restart, the desktop reopens every app from the last session. | A restart starts a clean desktop with no apps reopened. | open |
| 33 | The change from the login screen to the desktop flickers. | Logging in fades smoothly into the desktop with no flash. | open |

## Tempo, more

| # | What's wrong (plain English) | How I'll know it works | Status |
|---|---|---|---|
| 35 | Tempo has no graphic EQ (the largest gap left by the Audacity audit, item 22). | Tempo's editor has a graphic EQ with sliders per band. | open |
