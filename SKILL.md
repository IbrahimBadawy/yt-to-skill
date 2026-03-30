---
name: yt-to-skill
description: >
  Convert YouTube tutorial videos into Claude skills by extracting both audio transcript
  and visual content (code on screen, terminal commands, UI screenshots, diagrams, circuit designs).
  Use this skill whenever the user wants to learn from a YouTube video, create a skill from a video tutorial,
  extract knowledge from a video, or mentions converting/analyzing a YouTube link. Triggers on phrases like
  "make a skill from this video", "learn from this YouTube", "extract from this tutorial",
  "convert this video to a skill", or any YouTube URL combined with skill/knowledge extraction intent.
  Works for programming tutorials, robotics (KUKA), electronics (Tinkercad), automation, and any technical content.
---

# YouTube to Skill Converter

Converts YouTube tutorial videos into structured Claude skills by analyzing both the spoken content (transcript)
and the visual content (code, terminal, UI, diagrams) frame by frame.

## Why visual analysis matters

YouTube tutorials communicate most of their value visually — the code typed on screen, the terminal output,
the UI being built, the circuit being wired, the robot program being configured. A transcript alone misses
all of this. This skill extracts frames from the video and uses Claude's vision capabilities to read and
understand everything shown on screen.

## Prerequisites

The script will auto-install these if missing:
- `yt-dlp` — download YouTube videos
- `ffmpeg` — extract frames from video
- `youtube-transcript-api` — get video transcript

## How to use

### Step 1: Run the extraction script

```bash
python /path/to/yt-to-skill/scripts/yt_to_skill.py "YOUTUBE_URL" --output /home/claude/extracted-skill
```

**Options:**
- `--interval N` — Extract a frame every N seconds (default: 15). Use 5 for fast-paced coding tutorials, 30 for slower lectures.
- `--output DIR` — Where to save the extracted content (default: `./extracted-skill`)
- `--max-frames N` — Maximum number of frames to analyze (default: 120). Increase for longer videos.
- `--lang CODE` — Transcript language code (default: `en`). Use `ar` for Arabic videos.

### Step 2: Review the extracted content

The script produces:
```
extracted-skill/
├── raw_transcript.txt          # Full transcript with timestamps
├── frames/                     # Extracted video frames
│   ├── frame_0000_00m00s.jpg
│   ├── frame_0001_00m05s.jpg
│   └── ...
├── frame_analysis.json         # Claude's analysis of each frame
├── combined_knowledge.md       # Merged transcript + visual analysis
└── SKILL.md                    # Generated skill draft
```

### Step 3: Refine the generated skill

The auto-generated SKILL.md is a solid first draft. Review and improve it:
1. Check that code snippets were captured correctly
2. Verify technical terms and tool names
3. Add any domain-specific context the video assumed
4. Adjust the skill description for proper triggering
5. Test with sample prompts

### Step 4: Ask the user if they want to build the project

After the skill is generated and refined, **always ask the user** if they want you to actually build/implement the project that was taught in the video. Use AskUserQuestion with something like:

- "The skill has been created successfully. Would you like me to use it now to build the project from the tutorial?"

If the user agrees, use the generated SKILL.md as a guide to scaffold and implement the full project (create the directory, install dependencies, write all files, and run the dev server to verify).

## Frame Analysis Strategy

The script uses different analysis prompts depending on what's detected in each frame:

- **Code/IDE frames**: Extract the exact code, language, file name, and what's being implemented
- **Terminal/CLI frames**: Capture commands and their output
- **UI/Browser frames**: Describe the interface, layout, and interactions shown
- **Diagram frames**: Describe the architecture, flow, or schematic
- **Circuit/Hardware frames**: Identify components, connections, and configurations
- **Slide/Presentation frames**: Extract text content and key points
- **Robot/Automation frames**: Capture program structure, parameters, and configurations

## Important notes

- For long videos (>30 min), consider increasing `--interval` to 10 to reduce API calls
- The script batches frame analysis to manage API rate limits
- Arabic transcript support works if the video has Arabic captions/auto-captions
- Frame analysis uses Claude's vision API — ensure you have API access configured
- The generated skill is a DRAFT — always review and refine before using

## Troubleshooting

- **No transcript found**: The video might not have captions. The script will still extract and analyze frames.
- **Too many frames**: Increase `--interval` or decrease `--max-frames`
- **API rate limits**: The script includes automatic retry with backoff
- **Video download fails**: Check if the video is age-restricted or region-locked
