# JARVIS Companion (Windows, local only), latest: v11 (merge)
No network, no accounts, no payments, no email. Standard-library Python 3.10+. Run: `python -m jarvis_companion`. Always-on: run install.ps1 once.
- Every action except read-only ones shows a Windows approval popup. All actions are logged to Documents-free folder %USERPROFILE%\JarvisCompanion\actions.log.
- Files: only inside %USERPROFILE%\JarvisCompanion\workspace. Writes keep a .bak, deletes move to .trash.
- Commands: allowlist only, no shell, 20s timeout. Edit config.json to change it.
- Camera and mic: off by default. Turn on only by approval. Red KILL button or Ctrl+Shift+K turns both off. Camera snapshot needs opencv-python. Mic listening is not in v1.
- Not in v1: phone pairing/remote control (needs a secure channel), wake-word, email.

## v2 additions
- Security levels A-D (same meaning as the phone app): A auto-runs level 1 actions with logging, B default, C asks before reading files, D turns off shell, camera and mic. Changing the level asks first.
- Read-only: system_info, processes, large_files (files over 50 MB in workspace, Downloads, Desktop, Documents; lists only, never deletes).
- Local API (127.0.0.1 only, bearer token in config.json, no browser origins, host check, 30 requests per minute). This is the base for phone pairing. It is NOT reachable from the phone yet.

## v3 additions
- Memory manager on the laptop: memory_list, memory_search, memory_add, memory_edit, memory_delete. Same shape as phone v62 (categories general/preference/person/project/routine, 300 characters per item, 60 items). Local JSON store; a corrupt store is preserved, never overwritten. Memory text is never written to the action log.
- Skills on the laptop: skill_list, skill_add, skill_import, skill_export, skill_toggle, skill_delete. Same checks as phone v67 on add, import and at list time (a store tampered on disk shows its failed check): size limits, no links or URL schemes, no HTML tags, no override or secret wording, no action requests. No marketplace, no remote fetch, no tools. Skill prompt text is never written to the action log; names are, because the approval popup must show what is being approved.
- Running a skill with AI is NOT in v3: it needs the optional AI brain (v4).
- All actions go through the same approval popup and actions.log. Read-only actions (list, search, export) do not ask.

## v4 additions: optional AI brain and model manager
- Off until you save a key. Without a key the companion stays fully offline. Actions: ai_models (read-only, shows key saved yes/no, host, cost note, per-use suggestion), ai_set_key, ai_clear_key, ai_use (each asks first), ai_ask and skill_run (always ask, even at level A; the popup names the host your text goes to; blocked at level D).
- Providers: gemini, groq, openrouter, openai, together, xai (free tiers noted; paid ones say "may cost money"). One HTTPS call per approved ask, key sent in a header, no redirects, 30 s timeout, 4000 chars in, 8000 out. Text only, never executed.
- Keys are stored in plain text in config.json on this laptop (not a vault). They are never logged, shown or returned by any action.
- Not built: automatic per-task routing, local-only mode.
- Real provider calls untested (tests use a fake network function).

## v5 additions: agents
- agent_list/add/edit/toggle/delete, per-agent notes (500 chars, sent as data), agent_suggest + agent_approve/agent_reject (nothing created without approval), agent_audit (last 15 runs), agent_run.
- 5 built-in specialists plus your own, max 12. Agents only write text. No tools or access.
- agent_run: Head Manager plans, up to 4 specialists, synthesis, Problem Solver PASS/FAIL (a separate AI call, not real verification), one reopen. Max 9 AI calls, approved once with the host named. Blocked at level D.
- Agent names/prompts go through the same checks as skills (stricter than the phone).

## v6 additions: screen and input (code only, Windows runtime untested)
- battery_status (read-only, Windows ctypes). screenshot (needs Pillow; saved only in the workspace folder, never uploaded). type_text (max 200 chars), press_key (allowlist: enter, tab, esc, arrows, backspace, space, page/home/end; no Win key, no combos), mouse_move_click (on-screen only, 0-3 clicks).
- Screenshot and input have their own switches, OFF by default, turned on only by approval. Each use asks every time, even at level A. Blocked at level D. The KILL button also turns them off.
- Typed text is not written to the log; the popup shows only the character count.
- The Windows paths (ctypes, Pillow) were never run on Windows. Tests use fake backends.

## v7: two-laptop setup (code only, nothing installed)
New laptop = JARVIS brain. A second low-RAM laptop = encrypted backup store plus a simple screen view. No AI runs on the backup laptop.
### File tool (new laptop)
- fs_list, fs_read (read-only), fs_write, fs_delete, fs_restore, fs_recovery_list, folders_list, folder_allow, folder_revoke.
- Starts with ONE allowed folder: the JARVIS workspace. Add more only with folder_allow (asks first). Drive roots, your whole home folder, Windows/Program Files/AppData and JARVIS's own settings folder are refused. Widen only after the laptop is confirmed his to administer.
- Every change asks first. Delete and overwrite MOVE the old file to the recovery folder (manifest records the original path). Restore never overwrites. Single files only, no folder deletes. Symlink and ../ escapes are refused.
### Backup (new laptop to backup laptop)
- backup_now / backup_list / backup_restore. Needs `pip install cryptography` on the new laptop. Encrypts memory, skills, agents, audit and action log with AES-256-GCM (passphrase via scrypt, min 10 chars) BEFORE sending. config.json (API keys) is never included. Target must be a private home-network IP. Restore decrypts and validates first, moves current files to recovery, never overwrites the live action log.
- Backup side (stdlib only, light): `python -m jarvis_companion.backup_server --dir D:\JarvisBackups --token <16+ chars> --bind <backup laptop LAN IP>`. Stores encrypted blobs it cannot read, keeps the newest 30, home-network clients only. Status page at /; put a JARVIS index.html in <dir>\site\ for a screen view at /jarvis.
- Gaps: plain HTTP on the home Wi-Fi (backup is encrypted, but the bearer token and the status page are not); no automatic schedule yet (backup runs when asked); passphrase lost = backup unreadable; screen view is a static page, not live mirroring.
### Design only (not built): pairing between the two laptops
Phone/laptop pairing and live brain-to-backup-laptop control wait until the new laptop is set up and checked: one-time pairing code shown on the backup laptop, entered on the new laptop, per-device token, LAN only, each action still approved on the new laptop.

## v8: dashboard (code only, nothing installed)
`python -m jarvis_companion.dashboard` opens a local page (127.0.0.1:8770 only, no JavaScript). Daily look rotation from 6 looks (no repeat two days running), Next look (skip), pin, pick, rotation off, light/dark filter. Status pills and the Turn everything off button. Tests: test_v8.py (contrast, rotation, server security).

## v9: security fixes from the team review (tested here with fakes; NOT run on real Windows)
- **Same-origin bridge.** The dashboard server (127.0.0.1:8770) now also serves the JARVIS laptop app at `/app`, from a bundled copy in `jarvis_companion/web/index.html` (the same file as the jarvis-laptop repo). The page gets a per-session token (valid 8 hours, new on every start). `/act` runs an action only if the Host is 127.0.0.1 or localhost, the Origin is exactly this server, the fetch is same-origin, the token matches and the body is JSON. Other websites and other origins get 403. Every changing action still asks in the popup, and is logged. If the popup is not available (dashboard started without the window), `/act` refuses with 503. The page shows a small "Companion: connected" label. The zero-JavaScript dashboard at `/` still works as before and is the fallback. The phone repo and laptop repo stay separate. Without the companion the app runs standalone as before. The app does not call the companion for its own features yet; `window.__companion.act(action, args)` is the hook.
- **API keys encrypted at rest.** On Windows keys are protected with DPAPI (`ctypes`, no extra install), bound to this Windows user. Stored as `dpapi:...` in config.json. Older plain keys are upgraded at start. On other systems keys stay plain and the save message says so. A key that cannot be decrypted counts as "no key".
- **Backup server no longer sees the token on the network.** Requests are signed (HMAC-SHA256 over method, path, time, nonce and body hash). Old requests are refused after 2 minutes and a nonce can be used once. The old Bearer header works only if the server is started with `--allow-legacy-bearer`. Still plain HTTP, so the status page and encrypted backup files are visible on the LAN; the backup contents stay AES-256-GCM encrypted.
- **Approval popup comes to the front** (topmost and focused while it asks) and **DPI awareness** is switched on before any screen or mouse coordinates are used.
- Tests: `test_v9.py` (also `test_v7.py` updated for signed requests). All test files pass. The Windows-only parts (DPAPI calls, topmost popup, DPI awareness) have never run on Windows.
- v9.1 path-name guard (`test_v10.py`): every file path is refused if a part has ':' (hidden streams, except the drive letter), ends in a dot or space, is a short ~1 name (PROGRA~1), is a device name (nul, con, com1), or starts with \\ or //. Tested on Linux only, never on real Windows.
- v11 merge: the JARVIS laptop app is now served at http://127.0.0.1:8770/ with a per-session token in `<meta name="companion-token">`. The old zero-JS dashboard moved to /safe (kept; its kill button posts to /safe/kill). /app redirects to /. With the token, the Memory, Skills, Files, Models, Activity and Security panels use the companion (every change still asks in the Windows popup; KILL ALL does not wait). Models shows only whether a key is saved. Without the token (phone, GitHub Pages) the page uses localStorage as before. Tests: `test_v11.py` (server) and `test_v11_browser.js` (headless Chrome, needs puppeteer-core). Not run on real Windows.
