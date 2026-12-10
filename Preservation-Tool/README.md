# RKG Zomboid Preservation Tool v0.1 Alpha
Windows CLI, Python 3.10+ (standard library only). No automatic bulk downloads or existing Steam installation changes. Extract to any folder. Use a NEW archive folder on a large drive. Run commands from Command Prompt in the extracted folder.
 
## Setup
1. Install Python from https://www.python.org/downloads/windows/ (with Python launcher).
2. Download Valve SteamCMD from https://developer.valvesoftware.com/wiki/SteamCMD and extract into D:\RKG-Preservation\steamcmd. Do not use your normal Steam installation or Version Manager directory. Run steamcmd.exe once to update it, then quit.
3. For catalogue discovery obtain your own Steam Web API key from https://steamcommunity.com/dev/apikey. Enter it at the hidden prompt. Never share your key.
4. Use the commands below. Replace D:\RKG-Preservation with your chosen independent folder.

```
Launch.cmd --root "D:\RKG-Preservation" status
Launch.cmd --root "D:\RKG-Preservation" --login YOUR_STEAM_LOGIN --approve-download client
Launch.cmd --root "D:\RKG-Preservation" --approve-download server
Launch.cmd --root "D:\RKG-Preservation" --limit 10 discover
Launch.cmd --root "D:\RKG-Preservation" --limit 10 --approve-download download
Launch.cmd --root "D:\RKG-Preservation" verify
Launch.cmd --root "D:\RKG-Preservation" export
```

For client, use an account that owns the game; SteamCMD handles credentials/Steam Guard. Server and Workshop default to anonymous; if refused, use --login YOUR_STEAM_LOGIN. Steam may interrupt existing Steam sessions. The log contains SteamCMD output; treat it as private. If interactive login does not work, first authenticate in the isolated SteamCMD manually. Keep the SteamCMD directory private. No credentials are collected by the Python tool.

Discovery limit = pages (100 items requested per page), download limit = number of items per invocation. Repeat discover to resume cursor; refresh resets discovery cursor without removing existing records. Repeat download to resume pending/failed/running items. Default is just 10 downloads; explicitly increase only after examining status/free space. Single worker, 3-second interval by default; --delay 10 changes interval, --min-free-gib 50 changes reserve. This is request pacing, not a network throughput cap. Do not run multiple instances against the same archive. Ctrl+C stops the process; re-run to resume at item/page level. SteamCMD provides its own transfer recovery; byte-level resume is not guaranteed.

All Workshop results are considered, including B42-tagged items: tags are not proof of compatibility. B41-tagged items and known dependencies are prioritized. Dependency IDs returned as children are queued, but local mod.info dependency resolution is not yet implemented. The entire catalogue is not a proof of completeness, and unavailable/historical versions cannot be fetched. API access and pagination depend on Steam. Collections and non-mod entries may fail. To seed manually, create a whitespace-separated file of numeric Workshop IDs and run: Launch.cmd --root "D:\RKG-Preservation" seed ids.txt. Import an existing Workshop item directory named by its ID using the import action followed by its path. Import marks that item saved; keep local copies intact. 

Game downloads default to legacy41backup; --branch legacy41 selects the outgoing public branch. Archives are candidates until the exact version is manually checked in-game or via version metadata. Server branch availability is unverified. The game is not launched during preservation. Unsupported B41 may have security problems; avoid exposing servers publicly. Store private archives only; do not redistribute without permissions.

Archive layout: catalog.sqlite (SQLite, including JSON original metadata), catalog.csv export, steamcmd.log, games/client or games/server/<branch>-unverified/files, mods/<Workshop ID>/<content hash>/files and manifest.json. The SHA-256 manifests verify file contents; staging is separate. No existing snapshot is overwritten. Duplicate SteamCMD staging files consume extra storage. The disk check is advisory, not a hard quota, and unknown file sizes can exhaust disk. 
Version Manager integration: import from snapshot files only; no direct manager integration or game launch automation in this alpha. Workshop IDs and paths in CSV provide a future integration contract.
 
## Research / verification
- Official retirement notice: https://projectzomboid.com/blog/news/2026/12/update-on-build-41-and-back-up-betas/
- Valve QueryFiles cursor pagination and user authentication: https://partner.steamgames.com/doc/webapi/IPublishedFileService
- SteamCMD: https://developer.valvesoftware.com/wiki/SteamCMD
- SteamCMD command reference: https://github.com/dgibbs64/SteamCMD-Commands-List/blob/main/steamcmd_commands.txt
- App IDs: game 108600, dedicated server 380870.
API and SteamCMD syntax were researched, not live authenticated in this environment. Windows executable behavior and real SteamCMD output need a small smoke test. No games or Workshop files are included.
