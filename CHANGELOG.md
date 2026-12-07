# Changelog

## [2.3.2](https://github.com/guilhermewolf/spotify-slsk/compare/v2.3.1...v2.3.2) (2026-12-07)


### Bug Fixes

* **health:** stop flagging right files as wrong songs ([62fe731](https://github.com/guilhermewolf/spotify-slsk/commit/62fe731c115fa00e89a9d3e0d1fda72ca5117c74))
* **health:** stop flagging right files as wrong songs ([fe9a6e5](https://github.com/guilhermewolf/spotify-slsk/commit/fe9a6e5ba1c40538d86da8262768a7a66ebf928b))

## [2.3.1](https://github.com/guilhermewolf/spotify-slsk/compare/v2.3.0...v2.3.1) (2026-12-06)


### Bug Fixes

* **metadata:** log why FlareSolverr failed instead of the original 403 ([37699cb](https://github.com/guilhermewolf/spotify-slsk/commit/37699cbbd8bf9fa965835ab3bbdafc51f3a328d1))
* **metadata:** log why FlareSolverr failed instead of the original 403 ([40e2aaf](https://github.com/guilhermewolf/spotify-slsk/commit/40e2aafdb73bd9e4d732ad61e3f143a0f58d92de))

## [2.3.0](https://github.com/guilhermewolf/spotify-slsk/compare/v2.2.0...v2.3.0) (2026-12-06)


### Features

* **metadata:** retry Cloudflare-refused Beatport searches through FlareSolverr ([b8a1760](https://github.com/guilhermewolf/spotify-slsk/commit/b8a1760c339bd8fa53d57b0ab1846b75272dbeaa))
* **metadata:** retry Cloudflare-refused Beatport searches through FlareSolverr ([7f150e4](https://github.com/guilhermewolf/spotify-slsk/commit/7f150e4265c41135882df18a65fe9b4bdc034dec))

## [2.2.0](https://github.com/guilhermewolf/spotify-slsk/compare/v2.1.2...v2.2.0) (2026-12-06)


### Features

* AcoustID fingerprint check, Beatport metadata, remixer-aware matching ([df9a35a](https://github.com/guilhermewolf/spotify-slsk/commit/df9a35aa181bbf330ee0d252c4c3d04f568b6e84))
* **importer:** verify downloads by AcoustID audio fingerprint ([90a91f4](https://github.com/guilhermewolf/spotify-slsk/commit/90a91f434246eb33fa246f27dce250ffbc926d55))
* **metadata:** Beatport as a second metadata source ([1e66010](https://github.com/guilhermewolf/spotify-slsk/commit/1e6601088f0d0f1a50c5392e345524b1e4f1a136))


### Bug Fixes

* **health:** flag a wrong song by its filename and length together ([aa0c4df](https://github.com/guilhermewolf/spotify-slsk/commit/aa0c4dfaf175678087c48cf42ffbbc8f53b2ad36))
* **importer:** no fingerprint rejection of live or named-mix tracks ([f7231a1](https://github.com/guilhermewolf/spotify-slsk/commit/f7231a1d9e88d2a9163c4f8d2e441513936bc85e))
* **matching:** a title with two credited segments matches itself ([d62b435](https://github.com/guilhermewolf/spotify-slsk/commit/d62b435ba6b450ec24029d34534a465fbaa66319))
* **matching:** compare remixers, not just "a remix" ([87b7878](https://github.com/guilhermewolf/spotify-slsk/commit/87b787829442aebebcf000ddbdedbec4d9077bf4))
* **metadata:** tighten Beatport matching, tags and shutdown ([d39af32](https://github.com/guilhermewolf/spotify-slsk/commit/d39af32f06d6955123c6008e2f8e28c96b743e78))

## [2.1.2](https://github.com/guilhermewolf/spotify-slsk/compare/v2.1.1...v2.1.2) (2026-12-06)


### Bug Fixes

* **library:** no wrong song through reconcile or cross-playlist links ([913f0db](https://github.com/guilhermewolf/spotify-slsk/commit/913f0db871b20c53459132e08f8ae7554bb5cb07))
* **matching:** a title named only inside the artist credit is not the track ([e201c2e](https://github.com/guilhermewolf/spotify-slsk/commit/e201c2e501dfefbaa846de55ef0d711e842b9171))
* stop wrong songs entering through reconcile and cross-playlist links ([b669be6](https://github.com/guilhermewolf/spotify-slsk/commit/b669be65e77bda33d8b89c461cd2e974ef9ea068))

## [2.1.1](https://github.com/guilhermewolf/spotify-slsk/compare/v2.1.0...v2.1.1) (2026-12-01)


### Bug Fixes

* **reconcile:** heartbeat during startup reconciliation and speed up the local matcher ([1e70c42](https://github.com/guilhermewolf/spotify-slsk/commit/1e70c42121301dc6189d43854cd8dee4ca1ce794))
* **reconcile:** heartbeat during startup reconciliation and speed up the local matcher ([ccd5f8f](https://github.com/guilhermewolf/spotify-slsk/commit/ccd5f8f6abf7e953124349c19bdccc0b1118113a))

## [2.1.0](https://github.com/guilhermewolf/spotify-slsk/compare/v2.0.0...v2.1.0) (2026-10-16)


### Features

* **auth:** optional web UI login with hashed password and rate-limited attempts ([6d0cd4e](https://github.com/guilhermewolf/spotify-slsk/commit/6d0cd4e44da2616bf0290be08f17ce27eb904786))
* **backup:** daily verified DB backups with retention, and daily housekeeping ([20033ca](https://github.com/guilhermewolf/spotify-slsk/commit/20033ca0c852326b053751935c3b28619d7b47a3))
* **blocklist:** global blocklist of peer files and banned users ([612a04c](https://github.com/guilhermewolf/spotify-slsk/commit/612a04c11c5f2a3b9ec5b62a137bfbfc4220d747))
* **db:** schema v6 - track ISRC and a file_checks table ([b1b04df](https://github.com/guilhermewolf/spotify-slsk/commit/b1b04dff51b8f56d3a200294ad8f1a2277013382))
* **health:** structured health checks in /healthz and a /system/status page ([511bc1d](https://github.com/guilhermewolf/spotify-slsk/commit/511bc1d2a1cd3d42db95de5513478779d93bd82e))
* **history:** persistent event history with /history page ([7278fb4](https://github.com/guilhermewolf/spotify-slsk/commit/7278fb47438fccacdb393eac543ad9f7af7a3a1f))
* **importer:** fake-lossless detector ([e1bd96d](https://github.com/guilhermewolf/spotify-slsk/commit/e1bd96dd2718805d9e77905da5ea7ca6391ecf87))
* **importer:** ISRC as identity evidence; write it into tags ([71ce1b2](https://github.com/guilhermewolf/spotify-slsk/commit/71ce1b24b0f0d027bce5b97f0f680972b28ce524))
* **importer:** reject fake lossless downloads; retry suspect ones ([2a03b2c](https://github.com/guilhermewolf/spotify-slsk/commit/2a03b2c66dbd0bd9292ead6302797775ddfa9c78))
* **library:** cross-playlist dedupe via hardlinks (LINK_MODE) ([3d32c2c](https://github.com/guilhermewolf/spotify-slsk/commit/3d32c2c368700918b64266bbe220604c6d7115d5))
* **library:** playlist .m3u8 and cover.jpg in each playlist folder ([fcb9c8d](https://github.com/guilhermewolf/spotify-slsk/commit/fcb9c8df60012022966e6f65ac411516e3d63543))
* **library:** recycle bin retention for replaced files ([9b4d3af](https://github.com/guilhermewolf/spotify-slsk/commit/9b4d3afacb944b05eb4f311b0a6d94034c9b7559))
* **library:** rename preview + apply for existing files (/library/rename) ([4865f1f](https://github.com/guilhermewolf/spotify-slsk/commit/4865f1f71fd49caca9ee4c9812931f747e4463ac))
* **library:** resumable, report-only library health scan ([7d5ea92](https://github.com/guilhermewolf/spotify-slsk/commit/7d5ea925cdf52f461bbc26d3206ce8d599a5b7a7))
* **matching:** duration-aware candidate filtering and untagged fallback ([3f163f0](https://github.com/guilhermewolf/spotify-slsk/commit/3f163f08e8c27dc5c7dcc61bff93577160d49196))
* **matching:** reject implausibly small FLACs before download ([071134c](https://github.com/guilhermewolf/spotify-slsk/commit/071134ce7f6d5e974bd7581826f1bad76020a810))
* **matching:** release-profile terms — REQUIRED_TERMS / IGNORED_TERMS ([52318ac](https://github.com/guilhermewolf/spotify-slsk/commit/52318acaa27fa6f196ecdc441d0bcbec51f29a2b))
* **naming:** FILE_NAME_TEMPLATE for new imports, Lidarr-style sanitising ([e7303eb](https://github.com/guilhermewolf/spotify-slsk/commit/e7303eb29e2bf1352798b2477670555b19e4c548))
* **notify:** events, webhook and Subsonic providers, batching, backoff, secret settings ([dbc829b](https://github.com/guilhermewolf/spotify-slsk/commit/dbc829b17dcca7d39920bdfa933050638d9b1544))
* **quality:** candidates carry their quality; shown in interactive search ([a6f1d35](https://github.com/guilhermewolf/spotify-slsk/commit/a6f1d3553b0a8f634933a83665566f4cbe45f435))
* **quality:** cutoff-based quality upgrades; replaced files moved, not deleted ([b1684b7](https://github.com/guilhermewolf/spotify-slsk/commit/b1684b78f16182f1a72a6972c3b58332ecb483b9))
* **quality:** global quality profile, migrated from SLSKD_PREFERRED_FORMATS ([0b2400e](https://github.com/guilhermewolf/spotify-slsk/commit/0b2400e6f76001b635ac1e2455d6c0d9bf5bf839))
* **quality:** quality model — ladder, slskd/file classification, verdict demotion ([2e6a77a](https://github.com/guilhermewolf/spotify-slsk/commit/2e6a77a2d519be90661c10f4d65bd0d8cbc00cbe))
* **quality:** rank candidates like Lidarr's DownloadDecisionComparer ([9a73a4b](https://github.com/guilhermewolf/spotify-slsk/commit/9a73a4b5f8d1d0cde12c016262dbe3fe43142043))
* **queue:** live /queue page with cancel and cancel + blocklist ([2c9ea55](https://github.com/guilhermewolf/spotify-slsk/commit/2c9ea55acf21f1567cbc25dcfdec1e914afb8f6f))
* **search:** record why each slskd candidate was rejected ([7957ee1](https://github.com/guilhermewolf/spotify-slsk/commit/7957ee18c7438b954de65d71be56ba69d7e4ad89))
* **settings:** Quality profile editor ([ece9844](https://github.com/guilhermewolf/spotify-slsk/commit/ece984492081b8fdd2ad1e7ef534703a6dd3a874))
* **slskd:** typed models for slskd JSON + contract tests ([a3f100a](https://github.com/guilhermewolf/spotify-slsk/commit/a3f100ab8753a361deab496c7e965af0759bb83e))
* **system:** task scheduler with /system/tasks and deduplicated Run now; schema v9 ([1038069](https://github.com/guilhermewolf/spotify-slsk/commit/103806911fda4b124a6cf7ef57da06691397ea7e))
* **tags:** full Spotify tagging with cover art; schema v8; tag preview ([3fea5e5](https://github.com/guilhermewolf/spotify-slsk/commit/3fea5e59214c8a8b9ec22d158ce1c0321cd9772c))
* Tier 3 validation — fake-lossless detection, ISRC, library health scan & quarantine ([828081e](https://github.com/guilhermewolf/spotify-slsk/commit/828081e823a242c5d9d74e1fec5541ceb4009bf6))
* Tier 4 quality — profiles, cutoff upgrades, ranking, terms ([0cd8738](https://github.com/guilhermewolf/spotify-slsk/commit/0cd8738768812148cbc36c3aece32069896a658c))
* Tier 5 library — full tags & cover art, naming template, rename preview, hardlink dedupe, recycle bin, m3u8 ([97093bc](https://github.com/guilhermewolf/spotify-slsk/commit/97093bc0250bf288ceedcbe5d362e3c4ab6d402c))
* Tier 6 operations — scheduler, health checks, notifications, queue, backups, auth ([d94f6fc](https://github.com/guilhermewolf/spotify-slsk/commit/d94f6fcf2e47fb4f9332dfa5b3d5a66dd41c0319))
* Tier 7 UI/UX redesign ([71b7ac5](https://github.com/guilhermewolf/spotify-slsk/commit/71b7ac541f7cc404c510642fccece8d12b7fc788))
* **ui:** dashboard hierarchy, health summary, first-run empty state ([e5f13af](https://github.com/guilhermewolf/spotify-slsk/commit/e5f13afc5872c6b7caae1b73ebb42644a26f953e))
* **ui:** design system and grouped sidebar shell ([abf0204](https://github.com/guilhermewolf/spotify-slsk/commit/abf02042f11db5f04451d6e9c1fae8aa726d6738))
* **ui:** interactive search and manual grab on the track page ([38cc32f](https://github.com/guilhermewolf/spotify-slsk/commit/38cc32fa39bfac02730cf2d131c8bd07899983af))
* **ui:** login page matches the new shell ([8dab907](https://github.com/guilhermewolf/spotify-slsk/commit/8dab9074d62c4c68ddbfebe18ad9f434aed39baa))
* **ui:** playlist, track and interactive search pages ([ae3cdb7](https://github.com/guilhermewolf/spotify-slsk/commit/ae3cdb7f02a1cddd4514e044e5537a54cdee6c4e))
* **ui:** queue, history and blocklist ([ffcd61e](https://github.com/guilhermewolf/spotify-slsk/commit/ffcd61ea15337d292b0b8acb50d0d9a2fe144749))
* **ui:** say on the wanted page that re-searching keeps the blocklist ([8d24fdc](https://github.com/guilhermewolf/spotify-slsk/commit/8d24fdcec001830f65ea3f797de9d87cbed17379))
* **ui:** settings, system status, tasks and logs ([39d1d02](https://github.com/guilhermewolf/spotify-slsk/commit/39d1d02097b1b08dc1213fd70417df93950a0de3))
* **ui:** toasts for htmx actions via HX-Trigger, flashes kept for classic POSTs ([ba188f6](https://github.com/guilhermewolf/spotify-slsk/commit/ba188f6ee33f3f79a2f97af60956e46dfffb7f06))
* **ui:** wanted page with bulk search ([7137b9e](https://github.com/guilhermewolf/spotify-slsk/commit/7137b9e8a9e1049e19a5e16fe0d9b1a87dc21f06))
* **ui:** wanted, cutoff, library health and rename pages ([cff4b6e](https://github.com/guilhermewolf/spotify-slsk/commit/cff4b6eaaa981eab2a89557e7170ecacb6582c4c))
* **wanted:** "Cutoff unmet" tab with on-demand upgrade searches ([001e7da](https://github.com/guilhermewolf/spotify-slsk/commit/001e7daa2ad98e1042b6f3723d3b4aed0bddd869))
* **webui:** /library-health page with scan, quarantine and ignore ([75b66c9](https://github.com/guilhermewolf/spotify-slsk/commit/75b66c9ebc1ab0845c1a68d168004e3da32dcfc3))


### Bug Fixes

* **artwork:** Spotify CDN hosts only, no redirects, negative cache, size cap ([d5345b8](https://github.com/guilhermewolf/spotify-slsk/commit/d5345b8348367ec4820dd15cebe6571422f78673))
* **auth:** a half-configured login is an error, shown on Settings ([abae741](https://github.com/guilhermewolf/spotify-slsk/commit/abae7416ed25ef929705fca9bf81b2181c31d731))
* **auth:** bounded login rate-limit state; opt-in trusted proxy ([bd0a174](https://github.com/guilhermewolf/spotify-slsk/commit/bd0a174ab9d78c3d1301cce5473946b6022eb6c4))
* **backup:** backups are private - directory 0700, files 0600 ([ce7ceb7](https://github.com/guilhermewolf/spotify-slsk/commit/ce7ceb7721822a284f438944cd6331e480df6790))
* **blocklist:** blocklist only on definitive peer-file faults ([ef54900](https://github.com/guilhermewolf/spotify-slsk/commit/ef549008a60265edf812a69f831cd27a90161a17))
* **daemon:** library scan and backfill step between playlists, not only at cycle end ([3016253](https://github.com/guilhermewolf/spotify-slsk/commit/3016253cc9bec4185a77bd74a4cf838354822739))
* **dashboard:** show a new playlist's rows while its first sync runs ([b066516](https://github.com/guilhermewolf/spotify-slsk/commit/b06651644b8e8204779aa6d36b7ac1ba27af2f49))
* **download:** wait for a succeeded transfer to leave slskd's incomplete dir ([ebc5a30](https://github.com/guilhermewolf/spotify-slsk/commit/ebc5a30e101c9b590bf4d9188444912e69e1fd17))
* **grab:** only replace the old file when the import landed on that track ([3ac4662](https://github.com/guilhermewolf/spotify-slsk/commit/3ac46622fcf96e2a0851ae1c07fbacff598c20c0))
* **health:** name a missing SLSKD_API_KEY instead of "unreachable: ValueError" ([d931e40](https://github.com/guilhermewolf/spotify-slsk/commit/d931e4037541834208493c22a130eba37e49cd85))
* **health:** re-verify the library under the corrected matcher ([c49105b](https://github.com/guilhermewolf/spotify-slsk/commit/c49105bbcc7787aab4fbad2e33d8906cc85c9aab))
* **health:** re-verify the library under the corrected matcher ([39342c6](https://github.com/guilhermewolf/spotify-slsk/commit/39342c612edb4a1db4bc2e62fe440bb3b5f5af7d))
* **healthz:** no checks for anonymous callers when a login is configured ([0c81593](https://github.com/guilhermewolf/spotify-slsk/commit/0c8159309987b162110d1793efe36ee00c38d416))
* **history:** enforce a 1-day minimum retention regardless of env ([9a43ac9](https://github.com/guilhermewolf/spotify-slsk/commit/9a43ac9b5889f1c74af61118c4f0bfd35ed67ced))
* **history:** ignore out-of-range before_id instead of returning 500 ([171eaba](https://github.com/guilhermewolf/spotify-slsk/commit/171eaba75e034004ed6468df251e8f447d8109af))
* **housekeeping:** VACUUM heartbeats and never fails the task when locked ([8d9fc4c](https://github.com/guilhermewolf/spotify-slsk/commit/8d9fc4cd814502999d58504a60a67c3d59a63892))
* **importer:** an ok lossless verdict reports no "cutoff" ([9d520df](https://github.com/guilhermewolf/spotify-slsk/commit/9d520dfa51cf2791dff1dfbe78b4819fda13c13f))
* **importer:** fake lossless needs a consistent cutoff; no global ban ([a172f70](https://github.com/guilhermewolf/spotify-slsk/commit/a172f7007a1ffee5b7201ef59af6ce8e7dda1c49))
* **import:** keep track mismatches out of the global blocklist ([8601693](https://github.com/guilhermewolf/spotify-slsk/commit/8601693d3813691ffb94adac28024290be98924d))
* **library:** quality backfill never marks a missing file unreadable ([6f6154d](https://github.com/guilhermewolf/spotify-slsk/commit/6f6154d31c50ee91098ef93dfbc0e95b29bd99ad))
* **library:** quarantine only the flagged file, only inside the library ([7023c89](https://github.com/guilhermewolf/spotify-slsk/commit/7023c891d517306ef2c37016ecbd775f4ec0099d))
* **library:** the scan re-checks files when lossless thresholds change ([2130b71](https://github.com/guilhermewolf/spotify-slsk/commit/2130b717785875fb4bd049b5655fc3ce3fbe54ee))
* **logs:** stop per-request SQLite and per-call spotipy cache noise ([129479e](https://github.com/guilhermewolf/spotify-slsk/commit/129479ea86f6cc79875c4f8cef7e7e82fce6640c))
* **matching:** a swapped or extra title word is never a fuzzy match ([c4287ff](https://github.com/guilhermewolf/spotify-slsk/commit/c4287ff5ecc3154a7a21bd5ce2222de7497ea0a9))
* **matching:** album phrase is not title evidence; long cuts may run long ([1a6c18c](https://github.com/guilhermewolf/spotify-slsk/commit/1a6c18c3e70ac092ab94c80ab102ff2a045b79b1))
* **matching:** artist disambiguation suffixes and website noise caused false rejections ([a20a106](https://github.com/guilhermewolf/spotify-slsk/commit/a20a106030b6c941966907695634c5bd7f793bcf))
* **matching:** compare version keywords symmetrically ([e0edaea](https://github.com/guilhermewolf/spotify-slsk/commit/e0edaea99c1502061d209bffa4694b4ef07302f6))
* **matching:** drop co-credited artist segments from title coverage ([80a735e](https://github.com/guilhermewolf/spotify-slsk/commit/80a735e7be65645d3c2d8c9b5bf5d72cc5aaf2bf))
* **matching:** ignore artist disambiguation suffixes like "(US)" ([469bb08](https://github.com/guilhermewolf/spotify-slsk/commit/469bb0885a5f2f56381df808bb02454a4fa07d03))
* **matching:** require artist overlap and same version in score_track_match ([cabc236](https://github.com/guilhermewolf/spotify-slsk/commit/cabc23632d2a005405a6699fc3ca876900a3d865))
* **matching:** score candidate title and artist separately ([ef182be](https://github.com/guilhermewolf/spotify-slsk/commit/ef182becd69a358f8309801a1aba2e0a83e2f895))
* **matching:** split artist credits on ; x vs with, fold accents ([f3b46ff](https://github.com/guilhermewolf/spotify-slsk/commit/f3b46ff85d7d4dd4786f1bd3d76282661245b1c7))
* **matching:** split slskd peer paths on backslashes ([4fc73d5](https://github.com/guilhermewolf/spotify-slsk/commit/4fc73d57a45f4a420020f9b61dc5c410a3bf1251))
* **matching:** stop accepting wrong songs (path splitting, strict title/artist, version symmetry, verify requested track) ([999218b](https://github.com/guilhermewolf/spotify-slsk/commit/999218b685074e9242c064bf0dd1459db3c1eadc))
* **matching:** strip website noise from titles and filenames ([0197904](https://github.com/guilhermewolf/spotify-slsk/commit/01979049d4377c117a129ed2a0d76de651ac5b75))
* **matching:** terms match slskd paths with / separators; bad env regex logged ([0a2f094](https://github.com/guilhermewolf/spotify-slsk/commit/0a2f0942bc2cfe7ddb07cdb58d77e8647f497552))
* **matching:** verify a download against the requested track only ([599e39a](https://github.com/guilhermewolf/spotify-slsk/commit/599e39a22792d15fa4d2aeaeb8d3782b393b0901))
* **notify:** stream provider responses; read at most 64 KiB ([59086da](https://github.com/guilhermewolf/spotify-slsk/commit/59086da093bec6baa119bd9f29f3a4ee8d2509b7))
* **playlist:** m3u8 never overwrites a user's file; case-insensitive stale check ([034a434](https://github.com/guilhermewolf/spotify-slsk/commit/034a43447b3bec1849eb15a394c0218923bdeff9))
* **playlist:** never replace a user's cover; PNG covers get .png ([faf8088](https://github.com/guilhermewolf/spotify-slsk/commit/faf8088d4fa29e3e21c1506c68b71c3eb6448f2c))
* **playlist:** stale m3u8 check uses samefile, not casefold ([455b6ea](https://github.com/guilhermewolf/spotify-slsk/commit/455b6eaf1c604b58d174ae49969ca016796ca0da))
* **quality:** a malformed stored profile can never fail a cycle ([25559be](https://github.com/guilhermewolf/spotify-slsk/commit/25559be60340d111468fce72f0bd841d7b752e33))
* **quality:** unknown stored quality keys read as "unknown", never raise ([29b5015](https://github.com/guilhermewolf/spotify-slsk/commit/29b5015e23c37f5c1a008e38d66247196e1e86a1))
* **queue:** cancel only a listed transfer with a GUID id ([2170117](https://github.com/guilhermewolf/spotify-slsk/commit/2170117841fb591c26d86c1d001004eaeb25bd04))
* **queue:** keep the Actions column visible; cut long file names ([997ebad](https://github.com/guilhermewolf/spotify-slsk/commit/997ebadac1a7bc6ff2a798df6389b3328ef782b3))
* **queue:** name the track for the daemon's own transfers ([b929131](https://github.com/guilhermewolf/spotify-slsk/commit/b9291311c155f77c4c3665111f3feff24897501d))
* **ranking:** an unknown queue length ranks after every known queue ([594d27b](https://github.com/guilhermewolf/spotify-slsk/commit/594d27b066f22ef1dd1abb566e7594be07d736b1))
* **recycle:** retention counts from a recorded retirement time, not mtime ([d8737ee](https://github.com/guilhermewolf/spotify-slsk/commit/d8737ee5d1cc685fcdeda92f08af0e66428eae2c))
* **rename:** no churn between collision suffixes; preview flags collisions ([44ea55e](https://github.com/guilhermewolf/spotify-slsk/commit/44ea55e62d2bd5901fae744a5a22ed36577ab11e))
* **rename:** roll the file back when the DB update fails ([448edff](https://github.com/guilhermewolf/spotify-slsk/commit/448edfff7a1821bcc35dc4e62d05f4476ba5324c))
* **search:** ignore a stale interactive-search thread's late finish ([3865dfa](https://github.com/guilhermewolf/spotify-slsk/commit/3865dfac02bf425ecb08651d57d0e4278d61bca4))
* **search:** no query variant drops the title; release words are stripped ([9ddbfe4](https://github.com/guilhermewolf/spotify-slsk/commit/9ddbfe45471b793f61562c67794a4e312e5a208c))
* **search:** read slskd's camelCase bitRate field ([c1bae20](https://github.com/guilhermewolf/spotify-slsk/commit/c1bae2092dbfb1ee7416814da47406410852555a))
* **search:** treat every non-succeeded "Completed" transfer as failed ([476b6fd](https://github.com/guilhermewolf/spotify-slsk/commit/476b6fda312642a7d090ec2d64408c00b124dd0b))
* **slskd:** an unset SLSKD_API_KEY no longer kills the dashboard ([029c98d](https://github.com/guilhermewolf/spotify-slsk/commit/029c98d81db7960aa657a5ad0bb0975343128955))
* **slskd:** per-request HTTP timeout; default null usernames ([c08f9bd](https://github.com/guilhermewolf/spotify-slsk/commit/c08f9bd347caffb40de1edd0c062e9e1920de0b6))
* **stats:** count pending the same way on the dashboard and playlist page ([30c47b0](https://github.com/guilhermewolf/spotify-slsk/commit/30c47b0ebcfa42c60ebc45ecf264ecd8ce3e9952))
* **ui:** confirm playlist removal without inline JavaScript ([77ebae3](https://github.com/guilhermewolf/spotify-slsk/commit/77ebae3937aa2252c964cc9e8499e65f8f39898c))
* **ui:** keep the Grab column visible in interactive search results ([3ff9d2f](https://github.com/guilhermewolf/spotify-slsk/commit/3ff9d2f8dd4d31f19994cdb51904a28ab999cbd4))
* **ui:** polish found in the container screenshots ([7a1cf7d](https://github.com/guilhermewolf/spotify-slsk/commit/7a1cf7d591f19a8cdf57eb09f3a9d7f57560e7f5))
* **ui:** readable daemon phase labels instead of title case ([f60a079](https://github.com/guilhermewolf/spotify-slsk/commit/f60a0797b0ab045d8ed1565b21680c88344a2edb))
* **ui:** sidebar health badge reflects the worst structured check ([e577966](https://github.com/guilhermewolf/spotify-slsk/commit/e57796667ea719dc8572fe31984d87be54e5767e))
* **upgrade:** a version-tier upgrade never lowers quality ([ab133eb](https://github.com/guilhermewolf/spotify-slsk/commit/ab133ebeb757d485680528e69ef4c187869ea372))
* **upgrade:** delete the old file only when the import landed on this track ([c761519](https://github.com/guilhermewolf/spotify-slsk/commit/c761519803f09b23f23ac6732d3f8ced5e72ec81))
* **validation:** an ISRC mismatch never rejects on its own ([40234da](https://github.com/guilhermewolf/spotify-slsk/commit/40234da9a477b98d245e79f291e20f9ff828433f))


### Refactoring

* **config:** one module owns every tunable ([a03ada0](https://github.com/guilhermewolf/spotify-slsk/commit/a03ada08df6c0e90b4051639f6a6ced9fe51b6e2))
* **db:** split db.py into a package by table family ([200093e](https://github.com/guilhermewolf/spotify-slsk/commit/200093eaab17e824998346630afdfd7cf5bce7bb))
* dissolve app.py into daemon, spotify, importer, library, notify ([fa34aae](https://github.com/guilhermewolf/spotify-slsk/commit/fa34aaee6b351ea6d6cc088dbaac5f6e51a9ce91))
* **matching:** extract the matchers into a matching package ([ae7ac6b](https://github.com/guilhermewolf/spotify-slsk/commit/ae7ac6b7e016a19011b99c88ec698163691c4b87))
* **slskd:** split soulseek_api into slskd/{client,search,transfers} ([c505ba8](https://github.com/guilhermewolf/spotify-slsk/commit/c505ba8c7302d10157edd3015e501abde3b80029))
* Tier 2 foundation — modular package, typed slskd models, Python 3.12, dependency upgrades ([d7829c9](https://github.com/guilhermewolf/spotify-slsk/commit/d7829c93316e0969de5f604581e7f86fa2731dc0))
* **webui:** split routes into blueprints; one tag writer ([9cffb88](https://github.com/guilhermewolf/spotify-slsk/commit/9cffb88e96108295dae7b49b025a597588fc6588))


### Documentation

* blocklist policy, completion grace, playlist delete confirm, test count ([94dfdd6](https://github.com/guilhermewolf/spotify-slsk/commit/94dfdd6054776dec47890ef173de904aa5088d7e))
* CLAUDE.md and README for the new layout, Python 3.12, slskd 0.26 ([2113698](https://github.com/guilhermewolf/spotify-slsk/commit/21136989d0187870eaed52c1819c432414cce565))
* **claude:** document the wrong-song guards and slskd field shapes ([fa4993b](https://github.com/guilhermewolf/spotify-slsk/commit/fa4993b9dc18b3300eb9d338945b6fcddf7068d5))
* document schema v5, blocklist, history, interactive search, wanted ([d52b7a1](https://github.com/guilhermewolf/spotify-slsk/commit/d52b7a1cd05498711de95cfa4bb9a39b9289a44b))
* re-tagging a hardlinked file updates every playlist's copy ([847cd1b](https://github.com/guilhermewolf/spotify-slsk/commit/847cd1bc6291429e84cfd0bb0d1f6716ca58593d))
* release channels, cutting releases and RCs, conventional commits ([dec976b](https://github.com/guilhermewolf/spotify-slsk/commit/dec976b43a386b5615416cb4d334de4bfd239614))
* **settings:** describe the MP3 bitrate floors accurately ([912b734](https://github.com/guilhermewolf/spotify-slsk/commit/912b73458c23f5c20434c407a7dbfa962cfbb560))
* test count after the review fixes ([246cc7b](https://github.com/guilhermewolf/spotify-slsk/commit/246cc7b7b72964e1ec763f9126416ea9c9eb07c3))
* Tier 3 validation - CLAUDE.md and README ([635ebd5](https://github.com/guilhermewolf/spotify-slsk/commit/635ebd5d444ac7748d93b488e38f0ac97010030c))
* Tier 4 quality — model, profile migration, ranking, upgrades, schema v7 ([3a25b4b](https://github.com/guilhermewolf/spotify-slsk/commit/3a25b4b47c5458be29851fe451d89bf329072ce7))
* Tier 5 library - schema v8, tagger, naming, links, recycle bin, m3u8 ([01b5ed9](https://github.com/guilhermewolf/spotify-slsk/commit/01b5ed9b20e4c36b7b8f4cb79c74c972dfea4d3f))
* Tier 6 operations - scheduler, health checks, notifications, queue, backups, auth ([0c5cef2](https://github.com/guilhermewolf/spotify-slsk/commit/0c5cef29c496987c20553f7f3e6c4b2affe6abdd))
* Web UI design system, navigation and component conventions ([137eb6d](https://github.com/guilhermewolf/spotify-slsk/commit/137eb6d05c9ebbd2b0a40bbe8560dc9035b87658))


### CI

* container smoke test, Trivy image scan and run cancellation ([101a1ec](https://github.com/guilhermewolf/spotify-slsk/commit/101a1ec111866b1a965e2368d68f4a5f45f4d79a))
* Dependabot for pip, actions and the base image; tighten labeler ([f19ca48](https://github.com/guilhermewolf/spotify-slsk/commit/f19ca487983e235e0a29694a1896036be09604a5))
* gate releases on CI and automate them with release-please ([d0f38dc](https://github.com/guilhermewolf/spotify-slsk/commit/d0f38dcaad52b7f27a8ede22667213bd9429ea69))
* Tier 8 release pipeline — gated releases, smoke test, release-please, beta channel, Trivy, SBOM/provenance, Dependabot ([a48b502](https://github.com/guilhermewolf/spotify-slsk/commit/a48b5025d7badc693e270164ac16a32981fc8f13))
