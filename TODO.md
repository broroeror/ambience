# Ambience — to do

## Next up
- [ ] **AUR push** — `packaging/aur/` is ready (v0.1.0); the user pushes it with their SSH key.
      For later releases: tag, bump `pkgver`, update `sha256sums`, `makepkg --printsrcinfo > .SRCINFO`.

## Later — responsiveness (parked 2026-10-21: looks fine by eye; revisit if it ever feels late)
- [ ] **Measure first:** a "timing test" that flashes the screen and the lights together;
      film both with a phone in slow motion and count frames for the true end-to-end delay.
      Measured so far: our music analysis reacts 25 ms after a kick, beats are detected
      within 1 ms; the bridge → Zigbee → bulb trip is likely the largest part.
- [ ] **Screen: smarter smoothing** — react instantly to big changes (scene cuts, flashes),
      smooth only small flicker; would make Subtle/Moderate feel snappier without jitter.
- [ ] **Music: predict the beat** — lock onto the tempo and send each flash early by the
      measured bridge-to-bulb delay, so it lands *on* the beat. We hear the audio before it
      leaves the computer, which a phone listening through its microphone can't.
- [ ] **Music: quiet passages** — auto-levelling lifts a quiet background hum to full
      brightness on Intense; consider a minimum-loudness gate (seen in testing).

## Ideas
- [ ] "Copy a scene from another room" — would also bring Philips-gallery scenes the user
      added on the phone (they live on the bridge) into other rooms. The phone app's
      gallery CATALOGUE itself isn't reachable (app-side, Signify's copyright).
- [ ] Screen capture without the GPU→CPU copy: accept DMA-BUF frames and shrink them on the
      GPU (KWin would then skip its readback entirely). Bigger job; only if gaming still suffers.
- [ ] A "screen sync frame rate" choice (e.g. 15 / 30 / 60) if 30 isn't right for everyone.
- [ ] Create a screen-shaped entertainment area from within Ambience (the API allows it),
      instead of sending people to the phone app.
- [ ] "Save current lights as a scene."
- [ ] More gallery presets; maybe let people make their own.

## Done
- Scenes live on each room's page (2026-12): click plays + opens the scene panel (Static/
  Dynamic, speed, brightness); Light | Scene tabs; the gallery adds straight to the room.
  The separate Scenes page is gone (pages: 0 home, 1 room, 2 sync, 3 settings).
- Event stream no longer "reconnects" on silence (the bridge sends no keep-alives).
- Edge glow: the window's edge in the lights' colours (shader `gui/shaders/edgeglow.frag`,
  precompiled `.qsb`); pulses with sync via a ~30/s colour-only message. Settings: on/off,
  always / only while syncing, strength, width. (Offscreen screenshots need
  `QT_QUICK_BACKEND=rhi QSG_RHI_BACKEND=opengl` — the default software renderer skips shaders.)
- Choose what sync follows: music mode can listen to one app (followed by name across its
  streams), another output, or an input; screen mode can follow one window (portal types
  monitor|window, kind remembered next to the restore token) with "Choose again".
- Screen capture made cheap enough for gaming (4K/240 Hz, measured): exact `max-framerate=30/1`
  so KWin skips frames itself (a range fixated to 1 fps — screen sync had been running on ~1
  frame/s), no `always-copy`, two-step shrink, sync worker at nice 10. KWin +38%→+11% CPU,
  GPU +24%→~+6%, ours 53%→6%.
- `tools/screenshot.py` renders any page offscreen on the GPU (read-only on the bridge).
- Light-colour accents: sliders (a gradient of the lights, left → right) and the music level
  bars + beat dot take the lights' colours; faint lights drop out; amber when all are off.
- Settings page: bridge details + pair again, scroll speed, colour fade length, start with the
  computer (an autostart entry), version/licence/log folder. Saved in `settings.json`.
- Packaging: `packaging/PKGBUILD` (local build), `ambience` / `ambience-cli` launchers, desktop
  entry + icon.
- Milestone 1 — pairing, certificate pinning, keys in KWallet, DTLS entertainment streaming.
- Milestone 2 — Home + Room screens on live bridge state, glow design, instant scene
  preview, 700 ms colour fades.
- Milestone 3 — Scenes page, two-row strips, dynamic play + speed, own photos, gallery,
  delete scene, effect scenes, scrolling (hi-res wheels arrive as "touchpads" — decided by
  scroll phase).
- Milestone 4 — screen sync and music sync in a separate process, Sync page with live preview.
- Pairing inside the app (first run, or `AMBIENCE_PAIR=1` to re-pair), with a bridge identity
  check before any pairing request.
- Tray icon: close hides to the tray (sync keeps running), icon changes while syncing, menu
  with Open / Start-Stop sync / All lights off / Quit; single instance; `--hidden`.
- Lights go back to how they were when sync stops (Stop, Quit or an error): the scene that
  was playing is recalled again, everything else is restored light by light. The bridge
  itself leaves them on the last synced colour.
