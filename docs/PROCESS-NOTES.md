# Process notes — all lanes, one page (updated 2026-11-08)

Live board: REGISTRY.json (vf://registry). This file is the process
record: where each lane stands, what was decided, where the detail lives.
Lane logs hold per-lane depth; nothing here duplicates them.

## Lane states
- **tantrasara** (22 ch): rendered/sealed line. Frozen inputs.
- **shiva-sutras** (78 s): 70 finals rendered, chain running; s29 blocked
  (MMS alignment failure, needs scholar). Issues mostly white-gap owner
  calls; missing-audio under blanket bless.
- **nibbana** (10 n): 11,526 blocks, ZERO errors/warnings. English-only
  (no-Pali law); cold open on Sri Lanka 1988; 3s title holds n02-n10;
  cozy pass done; casting provisional (~434 calls); glossaries mined;
  draws + GIFs staged; motion banked. Awaits bless/confirm/approvals.
- **paramarthasara** (7 p): 9,893 blocks, ZERO errors/warnings. Sanskrit
  lane (verse fires natively). Owner opening + varied beats; casting
  provisional (330); glossaries mined; 8 FLUX stills rendered. Awaits
  scholar pass + bless + approvals.
- **tibetan-dead** (5 d): 5,139 blocks, ZERO errors/warnings. Sanskrit
  stays, Tibetan script banned. Death-toll drops proposed; mandala mark.
  Awaits prelim completion + bless + approvals.
- **deathworks** (5 w): 4,206 blocks, ZERO errors/warnings. Anubis +
  tombstone + phowa-pin banked. Awaits prelim completion + bless.
- **paratrishika** (36 v): 66,569 blocks, 0 errors, 36 warnings — ALL one
  class (single-verse display sections, structural). Shared-gate change
  would break frozen-proof, so recorded for owner disposition. 2248
  quotes sheeted; glossaries mined; lane wired (vNN). Awaits warning
  disposition + bless + approvals. Thumbnail: owner picks.

## Standing owner orders (law, not suggestions)
- Render gate: storyboard green + approval ONLY (2026-11-06).
- No-Pali (nibbana), Sanskrit-only-no-Tibetan (trilogy/deathworks).
- 3s title holds (nibbana n02-n10); death toll at death opens.
- White/transparent minimal visuals; emblem rim gate.
- Visual ladder: Deva+gloss → GIF motifs (must repeat) → drawn
  landscapes; draws never render unpromoted.
- Cozy voice (nibbana); Paramarthasara owner opening + varied beats.
- Renders on the render box only (Rule 8); free Fish always.

## Open owner calls (nothing moves without these)
Casting bless (all new lanes) · gloss confirms · per-unit approvals ·
warning disposition (paratrishika) · thumbnails (trilogy/paratrishika)
· GIF promotions + paid-gen confirms · ears + seals.

## Key files (MCP surfaces in parens)
- Visual law + maker sheets: docs/VISUALS.md, docs/GIFS.md,
  core/art_bank/draw-prompt.md (vf://visuals).
- Motion bank: core/art_bank/motion*.json (vf_motion).
- Per-video catalog: core/builders/catalog.py (vf_catalog).
- Lane logs: <repo>/[NIBBANA|PARAM|TIBETAN|DEATHWORKS|PARA]-INTAKE.md.
- Skills: core/skills/ (vf_skills, vf_skill, vf_skill_propose).
- Shorts automation: vf_shorts_mine + vf_roady_pack (MCP tools over pure
  helpers, tested), index + no-repeat law at projects/shorts/index.json,
  automation section in docs/SHORTS.md. Granny shorts at 20/50; Roady
   handcrafts follow one at a time per the roadman-shorts skill.

## 2026-11-17 ops session (agent, paratrishika untouched)
- Disk was the single blocker: root 96G at 98% (2.1G free); audio
  supervisor spun on the 1.5G disk guard all night (free bounced
  1.1-2.4G). Reclaimed ~0.8G safely: journal vacuum 509M (sudo),
  14 fish temp wavs 94M, videofactory __pycache__. Left alone:
  /tmp/vivek-tts 2.6G + /tmp/vivek-staging 1.2G (other agent's,
  files touched 04:40 today), node_modules ~4.5G (regenerable but
  other projects'), opencode.db 4.2G (live).
- R2 is the source of truth for shipped work, not local disk:
  finals publish-then-delete. vf_finals now merges the R2 listing
  (stem, bytes, url, source local|r2, verify present/absent).
- Board fixes (check CANONICAL, 36 passed + 2 new tests):
  vf_units + catalog._unit_ids enumerate short-slug lanes from
  projects/<lane>/storyboards so shorts lists 54 real slugs
  (all needs-review, 0 approvals) instead of s00-s53
  'missing-storyboard'. Regression tests in test_catalog.py.
- shiva-sutras: 77/78 finals on R2, s29 missing but lane is
  owner-closed (REGISTRY.json closed_lanes; gate may_render=false)
  so no launch — owner call. 65 verify.json on R2; 33 clean,
  32 report 'blocks unheard'. Decisive check on s47 (worst):
  downloaded mp4, independent faster_whisper transcription
  contains the 'missing' blocks' words; audio -25dB, zero dead
  air. Verdict: ordered_subsequence exact-word matcher false
  negatives (diacritic/Sanskrit normalization), NOT missing audio.
  Do not re-render. Matcher fix proposed, not applied (loosening
  a gate needs owner direction).
- Audio queue (complete.py QUEUE) already covers every residual:
  p06/p07, d02-d05, w01-w05 all approved-ready; deathworks wNN
  resolves to slugs correctly (verified in log). All were only
  disk-starved. nibbana audio n01-n10 complete on R2.
- shorts: 54 storyboards, 0 approved_* -> approval-blocked, owner call.
