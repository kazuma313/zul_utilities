---
name: photo-dump
description: Vertical 9:16 "photo dump" recap for Instagram Story, Reels and TikTok - photos and phone clips land one by one as cards on the beats and half beats of a song, titles appear letter by letter, every file in the footage folder is used exactly once, and the Instagram Story account name and reply box areas stay clear. Three themes - story (white-framed cards piling up on paper with month labels and film-camera date stamps), full (every moment fills the screen with a crop that keeps people in view) and credits (one big card on the left and credits rolling in the right column). Use whenever the user mentions "photo dump", a photo recap of a year or month, photos that drop on the beat, piled photo cards, a Story video from phone photos and videos, or gives a folder of photos and videos with a song and asks for "a video like this". Holds a plan and proxy script (ffmpeg), optional people detection (RF-DETR), a preview sheet, and a Remotion template that renders what the plan says.
version: 1.0.2
license: MIT (skill code and template code); Remotion itself uses the Remotion License - free for individuals and companies of up to 3 people, a paid company license above that; Oswald, Poppins and Share Tech Mono load from Google Fonts at render time (SIL Open Font License 1.1) and are not bundled; the optional people detection runs RF-DETR through the Zul detection extra (rfdetr 1.11.2 is Apache 2.0 and marks the keypoint preview weights Apache-2.0)
requires:
  python: ">=3.10"
  node: ">=18"                 # Remotion in the copied template (npm install)
  pip: []                      # the scripts use the standard library; ffmpeg does the video work
  system: [ffmpeg, ffprobe]
  skills:
    - clip, in the folder next to this one (scripts/prepare_footage.py for the grades, the mirrored-video fix and the music copy; scripts/analyze_audio.py for the beats)
  optional:
    - Zul detection extra (RF-DETR keypoint and numpy) for scripts/detect_people.py
    - librosa for clip's analyze_audio.py (run with uv run --with, nothing installed in the project)
    - langchain-core (only for the tools pratinjau_dump_tool and siapkan_dump_tool)
  model: vision-capable chat model for the agent (it orders the moments and checks the preview sheets); RF-DETR keypoint preview for people boxes (optional, weights cached on first use)
entry: photo_dump_skill.py
functions:
  - salin_template(folder_tujuan) -> str (copies assets/template without node_modules and out; refuses a folder that has files)
  - pratinjau_dump(path_dump, path_jpg) -> str (one sheet with a frame of every slot and its focus, visible-part and credit-column boxes, no encoding; path_jpg ends in .jpg and sits outside the footage folder)
  - siapkan_dump(path_dump, folder_proyek) -> str (proxies in public/footage, the song in public/music and src/dump/plan.json; PERINGATAN lines for short beats.json, short videos, wide titles and fast credits)
tools:
  - pratinjau_dump_tool (photo_dump_skill.py; None without langchain-core)
  - siapkan_dump_tool (photo_dump_skill.py; None without langchain-core)
scripts:
  - scripts/build_dump.py (dump.json -> --preview sheet, or --project proxies and plan.json; importable - Beats, focus_box, tilt, story_card, credits_card, cover_layout, visible_part, pile, label_runs, reveal_masks, timeline, beats_cover, title_frames, load_dump, every_file_once, read_date, stamp, preview, build)
  - scripts/detect_people.py (people.json with person boxes for every photo and twice a second for every video, upright and unmirrored like the proxies; importable - read_frames, detect_folder, rfdetr_finder)
assets: [assets/template (Remotion project - composition PhotoDump 1080x1920 30 fps for the themes story, full and credits; it draws only what src/dump/plan.json says)]
env:
  PHOTO_DUMP_ROOT: folder that the preview sheet and the project folder must be inside for the Python functions and tools (default the working folder)
inputs:
  - dump.json (theme, grade, end, beats or bpm, music (an audio or video file) and music_start, people, resets, date_stamp, ignore, slots, titles, credits; every time is in beats)
  - one folder of photos (.jpg, .jpeg, .png, .webp) and videos (.mp4, .mov, .mkv, .webm, .m4v, .avi), each used exactly once; .heic, .heif and .hif photos are reported until they are converted with utilities/heic_ke_jpg
  - one song
outputs: [mp4 (1080x1920, 30 fps), jpg (preview sheet), people.json, src/dump/plan.json]
limits:
  safe_zone: the top 270 px and bottom 230 px stay clear of story and credits cards, labels and titles (Instagram Story account name and reply box); titles that enter them are rejected
  beats: clip's analyze_audio.py reads 35 s unless --length is set; build_dump warns when end passes the last beat in beats.json
  credit_speed: warns above 0.45 frame heights per second
  render_concurrency: 6 (npm run render in the template)
  media_in_repo: none - footage, songs, people.json, preview sheets and renders stay outside the repository
verified: 2026-12-21 - tests/ (56) cover the beat timing, the focus box, the three layouts and the Story safe zone, the card pile, labels and title masks, the dump.json checks and the every-file-once rule, the template files, the root guard, and ffmpeg runs on synthetic testsrc and color footage (vertical, landscape, still, mirrored) for the preview sheet, the proxies, the dates and detect_people's frame reader, without a model or network; a render check on synthetic footage (vertical and landscape testsrc2 clips, two gradient photos with a yellow stand-in box for a person, a clip stored with a mirrored display matrix, a 120 BPM click track) built all three themes and rendered each 8 s video with Remotion 4.0.550 at concurrency 6 (the first, story, took 1 min 44 s including the bundle); key frames matched the plan by eye, the clicks in the render fell every 0.50 s from 0.00 s like the cards, and the music fade measured 0.93, 0.69 and 0.45 of the source against 0.88, 0.66 and 0.45 expected over the last 14 frames; tsc --noEmit is clean on the default plan and on the three built plans; clip's analyze_audio.py (uv run --with librosa, --length 10) found 18 beats on the click track from 1.02 s, each within 0.03 s of a click (it missed the clicks at 0.0 and 0.5 s), and build_dump read that beats.json as it is; detect_people ran the RF-DETR keypoint model on the synthetic folder (27 frames, no people, 56 s with the model load) and on the sample portrait that ships with matplotlib (1 person, score 0.81), and the credits card for that portrait shrank until the person's right edge stopped at x=775; the render check also found two credits-theme problems fixed before release - the date stamp sat under the credit column on wide cards (it moves to the bottom left in that theme) and the credit shade stayed after the roll (it now fades out over 10 frames); 1.0.1 accepts only an audio or video file as music, because copy_music copies it as it is into public/music; 1.0.2 looks up ffmpeg and ffprobe only in absolute PATH folders and runs them by full path (in 1.0.1 an ffmpeg.exe in the working folder could run instead of the installed one on Windows)
---
