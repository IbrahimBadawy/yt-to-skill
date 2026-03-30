# yt-to-skill

**Turn any YouTube tutorial into an executable Claude Code skill — in one command.**

> Watch a tutorial. Extract the knowledge. Build the project. All automated.

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![Claude Code](https://img.shields.io/badge/Claude_Code-skill-blueviolet.svg)](https://claude.ai/claude-code)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## The Problem

YouTube tutorials are packed with knowledge — but it's trapped in video format. You can't copy code from a video. You can't search a 45-minute tutorial for that one config line. And watching at 2x speed doesn't help when you need the exact shader code from minute 23.

## The Solution

**yt-to-skill** extracts _everything_ from a YouTube tutorial — the spoken words, the code on screen, the terminal commands, the UI, the diagrams — and converts it into a structured Claude Code skill that you can use to instantly rebuild the project.

### How It Works

```
YouTube Video ──> Transcript + Frame Extraction ──> AI Vision Analysis ──> Structured Skill ──> Build the Project
```

1. **Downloads** the video and extracts the transcript
2. **Captures frames** at regular intervals (every 15s by default)
3. **Analyzes each frame** with Claude Vision — reads code, terminal output, UI elements, diagrams
4. **Merges** transcript + visual analysis into structured knowledge
5. **Generates** a ready-to-use SKILL.md file
6. **Asks** if you want to build the project right away

## Demo

**Input:** A 45-min Three.js tutorial video

**Output:** A complete skill that Claude Code uses to build the entire project — 3D Earth with custom GLSL shaders, day/night textures, atmospheric glow, and scroll animations. Every line of code extracted from the video.

<p align="center">
  <em>Example: A 45-min Three.js tutorial converted into a skill that builds the entire project automatically.</em>
</p>

## Quick Start

### 1. Install as a Claude Code Skill

```bash
# Clone into your Claude Code skills directory
git clone https://github.com/YOUR_USERNAME/yt-to-skill.git ~/.claude/skills/yt-to-skill
```

### 2. Use It

Just paste a YouTube URL in Claude Code:

```
Convert this video to a skill: https://www.youtube.com/watch?v=...
```

Or use the slash command:

```
/yt-to-skill https://www.youtube.com/watch?v=...
```

That's it. Claude Code will:
- Extract the transcript and frames
- Analyze every frame for code, commands, and visual content
- Generate a structured skill
- Ask if you want to build the project

### 3. Standalone Usage (without Claude Code)

```bash
python scripts/yt_to_skill.py "https://www.youtube.com/watch?v=VIDEO_ID" \
  --output ./my-skill \
  --interval 15 \
  --lang en
```

## What It Extracts

| Frame Type | What's Captured |
|---|---|
| Code / IDE | Exact code, language, filename, what it does |
| Terminal / CLI | Commands and their output |
| Browser / UI | Interface layout, URLs, interactions |
| Diagrams | Architecture, flow, components |
| Slides | Text content, key points |
| Circuits / Hardware | Components, connections, pin numbers |
| Robot Programs | Motion commands, parameters, structure |

## Options

| Flag | Default | Description |
|---|---|---|
| `--output DIR` | `./extracted-skill` | Output directory |
| `--interval N` | `15` | Extract a frame every N seconds |
| `--max-frames N` | `120` | Max frames to analyze |
| `--lang CODE` | `en` | Transcript language (`en`, `ar`, `es`, etc.) |
| `--api-key KEY` | `$ANTHROPIC_API_KEY` | Claude API key for vision analysis |
| `--skip-analysis` | `false` | Extract frames only, skip AI analysis |
| `--skip-dedup` | `false` | Keep duplicate frames |
| `--no-check-cert` | `false` | Skip SSL verification |

## Output Structure

```
extracted-skill/
├── raw_transcript.txt          # Full transcript with timestamps
├── video_info.json             # Video metadata (title, channel, duration)
├── frames/                     # Extracted video frames
│   ├── frame_0000_00m00s.jpg
│   ├── frame_0001_00m05s.jpg
│   └── ...
├── frame_analysis.json         # Claude's analysis of each frame
├── combined_knowledge.md       # Merged transcript + visual analysis
└── SKILL.md                    # Ready-to-use Claude Code skill
```

## Requirements

Auto-installed if missing:

- **Python 3.8+**
- **yt-dlp** — video download
- **ffmpeg** — frame extraction
- **youtube-transcript-api** — transcript retrieval

For frame analysis (optional but recommended):
- **Anthropic API key** — set `ANTHROPIC_API_KEY` environment variable

## Use Cases

- **Learn faster** — Extract all code from a coding tutorial without pausing and retyping
- **Build instantly** — Go from "watching a tutorial" to "running the project" in minutes
- **Create documentation** — Turn video walkthroughs into written guides
- **Knowledge base** — Build a searchable library of skills from your favorite channels
- **Onboarding** — Convert training videos into actionable skills for your team
- **Multi-language** — Works with any language that has YouTube captions

## Tips

- For fast-paced coding tutorials, use `--interval 3` to capture more frames
- For long lectures (>30 min), use `--interval 10` to stay within API limits
- The generated SKILL.md is a solid first draft — review and refine for best results
- Without an API key, you still get transcript + frames (no vision analysis)

## How It Differs from Just Reading the Transcript

Transcripts miss **everything visual**:

| What You Miss | Example |
|---|---|
| The actual code | "Now let's paste this in" — paste _what_? |
| File structure | "Create this file here" — _where_? |
| Terminal output | "You should see this" — see _what_? |
| UI interactions | "Click on this button" — _which_ button? |
| Error messages | "If you get this error" — _which_ error? |
| Configuration | "Set it to these values" — _what_ values? |

**yt-to-skill** reads the screen. It sees the code. It captures the config. Nothing is missed.

## Contributing

PRs welcome! Areas that could use help:

- [ ] Support for playlist conversion (batch processing)
- [ ] Local LLM support for frame analysis (Ollama, etc.)
- [ ] Browser extension for one-click conversion
- [ ] Better scene change detection (reduce duplicate frames)
- [ ] Support for live coding streams (Twitch, etc.)

## License

MIT License — see [LICENSE](LICENSE) for details.

---

<p align="center">
  <b>Stop watching tutorials. Start building.</b>
  <br><br>
  <a href="https://github.com/YOUR_USERNAME/yt-to-skill">Star this repo</a> if you find it useful.
</p>
