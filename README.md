# Cyber Serpent — Pygame Edition

A polished, asset-free arcade snake game with a neon cyber aesthetic and pseudo-3D presentation.

## Features

- Perspective-tapered playfield with depth, board extrusion, lighting and animated scan line
- Glossy, shaded snake segments with highlights and a rendered head
- Neon food orbs, timed bonus cores, glow and particle effects
- Classic endless mode and 90-second Time Attack mode
- Easy, Normal and Hard difficulty settings
- Pause, resume, restart, help and settings screens
- Local high-score and games-played persistence in `cyber_serpent_save.json`
- No external images, fonts or audio assets required

## Install and run

```bash
python -m pip install pygame
python cyber_serpent.py
```

## Controls

| Action | Controls |
|---|---|
| Move | Arrow keys or W / A / S / D |
| Pause / resume | P or ESC |
| Resume while paused | P, ESC or SPACE |
| Restart after game over | ENTER, SPACE or R |
| Return to menu while paused | Q |
| Fullscreen | F11 |

## Game modes

- **Classic Run:** survive as long as possible and build your score.
- **Time Attack:** earn the highest score within 90 seconds.

Cyan food gives 10 points. A bonus core may appear after every fifth food pickup; collecting it gives 30 points before it expires.

## Visual note

Pygame is a 2D framework. This project creates a 2.5D / 3D-inspired look using perspective projection, layered geometry, highlights, shading, shadows and glow. It does not require OpenGL or a 3D asset pipeline.

## Project concept / brainstorming direction

**Cyber Serpent: Neon Protocol** — a premium arcade product concept built around short, replayable sessions. The visual identity uses a dark indigo interface, cyan energy, purple system accents and gold bonus cores. The two modes support both relaxed score chasing and a competitive timed challenge. A future commercial release could expand this foundation with online leaderboards, daily challenges, unlockable serpent skins, achievements, cloud profiles and controller/mobile support.

## Packaging checklist for a release

- Test on the target operating systems and screen sizes.
- Add automated gameplay tests for collision, growth, scoring and save-data migration.
- Add audio, accessibility options and controller support if required by the audience.
- Replace local JSON scores with authenticated server-side profiles before enabling online leaderboards.
- Add an installer or package the app with PyInstaller after validating the final build.
