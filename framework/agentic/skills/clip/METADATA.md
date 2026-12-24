---
name: clip
description: Year-end recap video in the "Clip" style, edited like the end of a film - a year that rolls over (2026 to 2027) on a calm wide shot, a beat drop into a fast montage of 0.4 s hard cuts, white right-aligned credits that scroll slowly over a dark gradient, then one held sunset shot and a fade to black. Use whenever the user mentions "Clip", asks for a year recap ("recap tahun", "rekap 2026"), a new-year video, "goodbye 2026 welcome 2027", a memory montage with scrolling credits or cinematic end credits, or gives footage and a song and asks for "a video like this". Holds measured timing, typography and animation curves, a Remotion template, a footage script that crops phone video to 16:9 from a plan the agent checks on a contact sheet and can even out the colour of footage from different cameras, and a music script that finds the drop on a beat at the start of a lyric line.
version: 1.1.2
license: MIT (skill code and template code); Remotion itself uses the Remotion License - free for individuals and companies of up to 3 people, a paid company license above that; Oswald and Poppins load from Google Fonts at render time (SIL Open Font License 1.1) and are not bundled
requires:
  python: ">=3.10"
  node: ">=18"                 # Remotion in the copied template (npm install)
  pip: []                      # the scripts use the standard library; ffmpeg does the video work
  system: [ffmpeg, ffprobe]
  optional:
    - librosa and faster-whisper (scripts/analyze_audio.py; run with uv run --with, nothing installed in the project)
    - langchain-core (only for the tools pratinjau_clip_tool and siapkan_footage_clip_tool)
  model: vision-capable chat model for the agent (it picks moments and crops from contact sheets); faster-whisper large-v3-turbo on CPU for lyric timing (optional)
entry: clip_skill.py
functions:
  - salin_template(folder_tujuan) -> str (copies assets/template without node_modules; refuses a folder that has files; folder_tujuan must be inside CLIP_ROOT)
  - pratinjau_rencana(path_plan, path_jpg, intro_frames, clip_frames) -> str (one sheet with the first cropped frame of every moment, no encoding; path_jpg ends in .jpg and is never a footage file of the plan)
  - siapkan_footage(path_plan, folder_proyek, intro_frames, clip_frames) -> str (public/footage/*.mp4 at 1920x1080 30 fps and src/clip/footage.json)
  - durasi_video(jumlah_klip, intro_frames, clip_frames) -> float (seconds)
tools:
  - pratinjau_clip_tool (clip_skill.py; None without langchain-core)
  - siapkan_footage_clip_tool (clip_skill.py; None without langchain-core)
scripts:
  - scripts/prepare_footage.py (plan.json or quick mode -> normalised footage and footage.json; --preview for the crop sheet; --spread for the colour spread across a folder; turns mirrored videos back; importable - crop_filter, framing, mirrored, match_filter, measure, color_spread, final_filter, load_plan, plan_jobs, preview_plan, render_plan)
  - scripts/analyze_audio.py (tempo, beats, clip length options and drop candidates; --words adds Whisper word and phrase times; importable without librosa - drop_candidates, clip_frame_options)
  - scripts/measure_intro.py (measures the intro text on a rendered still, to recalibrate src/clip/fonts.ts after a font change)
assets: [assets/template (Remotion project - ClipLandscape 1920x1080 and ClipVertical 1080x1920 letterbox)]
references: [references/analysis.md (frame-by-frame breakdown, phrase and beat times, measurements and the method used to learn the style)]
env:
  CLIP_ROOT: folder that the preview sheet and the project folder must be inside for the Python functions and tools (default the working folder)
inputs:
  - plan.json (hero, outro and clips, each with src, start, crop_y, crop_x and note; grade none, cinematic or unified; music and music_start; crop_x and crop_y are numbers 0 to 1, start and music_start numbers 0 or more; music is an audio or video file)
  - video files (.mp4, .mov, .mkv, .webm, .m4v, .avi) and photos (.jpg, .jpeg, .png, .webp) as still clips
  - one song
outputs: [mp4 (16:9), mp4 (9:16 letterbox), jpg (crop preview sheet)]
limits:
  clip_frames: 12 (0.4 s); change the number of clips, not the clip length, to change the duration
  duration: (introFrames + clips x clipFrames + 131) / 30 s; 50 clips = 29.5 s
  credit_speed: 0.22 to 0.42 frame heights per second (the reference is 0.31); the template warns outside it
  render_concurrency: 6; the default (all cores) can fail with "Could not extract frame from compositor"
  media_in_repo: none - footage, songs, renders and the reference video stay outside the repository
verified: 2026-12-20 - the template matched the reference side by side within a few pixels at frames 4 to 156 and on the credits at frames 170 to 840 (29.50 s against 29.53 s); one real project built from 11 phone videos and 6 photos (plan.json with checked crops, cinematic grade) rendered to 16:9 and 9:16 with Remotion 4.0.550 at concurrency 6 in about 2 minutes; the drop landed at 5.13 s and the cuts every 0.40 s up to 25.13 s; analyze_audio picked the beat at 5.11 s on the reference song; tests/ cover the crop filter, the drop ranking, the plan checks, the template timing and credit length, and an ffmpeg run on synthetic testsrc footage (vertical, landscape, still) without a model or network; 1.0.1 rejects plan numbers that are not numbers in range (in 1.0.0 a crop_x string could add its own ffmpeg filter), keeps the preview sheet and the project inside CLIP_ROOT, and never writes the sheet over a footage file; 1.1.0 adds grade unified - on synthetic warm, cool, dark, flat and 10-bit HLG clips the spread of brightness fell from 0.091 to 0.054, warm-cool from 0.212 to 0.056 and green-magenta from 0.125 to 0.021 (cinematic 0.096, 0.194 and 0.117), and the HLG clip measured 0.014 (black) when colorlevels ran before format=gbrp; the same per-moment method, built in a real 82-clip project, lowered the spread against one shared film filter from 0.153 to 0.102 (brightness), 0.140 to 0.079 (warm-cool), 0.051 to 0.023 (green-magenta) and 0.119 to 0.076 (saturation); a video tagged rotate 270 plus mirror now comes out the same as the same video tagged rotate 270; 1.1.1 accepts only an audio or video file as music (in 1.1.0 a plan could name any file, and copy_music copied it as it is into public/music) and keeps the salin_template target inside CLIP_ROOT; 1.1.2 looks up ffmpeg and ffprobe only in absolute PATH folders and runs them by full path (in 1.1.1 an ffmpeg.exe in the working folder could run instead of the installed one on Windows)
---
