#!/usr/bin/env python3
"""
YouTube to Skill Converter
Extracts transcript + visual content from YouTube tutorials and generates a Claude skill.

Usage:
    python yt_to_skill.py "https://youtube.com/watch?v=..." --output ./my-skill
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import base64
import textwrap
from pathlib import Path
from datetime import timedelta


# ─────────────────────────────────────────────
# 1. Dependency Management
# ─────────────────────────────────────────────

def ensure_dependencies():
    """Install required packages if missing."""
    deps = {
        "yt_dlp": "yt-dlp",
        "youtube_transcript_api": "youtube-transcript-api",
    }
    for module, package in deps.items():
        try:
            __import__(module)
        except ImportError:
            print(f"📦 Installing {package}...")
            subprocess.check_call([
                sys.executable, "-m", "pip", "install", package,
                "--break-system-packages", "-q"
            ])

    # Check ffmpeg
    if not shutil.which("ffmpeg"):
        # Try adding ffmpeg-downloader path on Windows
        ffdl_path = Path.home() / "AppData/Local/ffmpegio/ffmpeg-downloader/ffmpeg/bin"
        if ffdl_path.exists():
            os.environ["PATH"] = str(ffdl_path) + os.pathsep + os.environ.get("PATH", "")
        if not shutil.which("ffmpeg"):
            print("📦 Installing ffmpeg via ffmpeg-downloader...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", "ffmpeg-downloader", "-q"])
            subprocess.check_call([sys.executable, "-m", "ffmpeg_downloader", "install", "-y"])
            if ffdl_path.exists():
                os.environ["PATH"] = str(ffdl_path) + os.pathsep + os.environ.get("PATH", "")


ensure_dependencies()

import yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi


# ─────────────────────────────────────────────
# 2. Video Info & Download
# ─────────────────────────────────────────────

def extract_video_id(url: str) -> str:
    """Extract video ID from various YouTube URL formats."""
    patterns = [
        r'(?:v=|/v/|youtu\.be/)([a-zA-Z0-9_-]{11})',
        r'(?:embed/)([a-zA-Z0-9_-]{11})',
        r'^([a-zA-Z0-9_-]{11})$',
    ]
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    raise ValueError(f"Could not extract video ID from: {url}")


def get_video_info(url: str, no_check_cert: bool = False) -> dict:
    """Get video metadata without downloading."""
    ydl_opts = {"quiet": True, "no_warnings": True}
    if no_check_cert:
        ydl_opts["nocheckcertificate"] = True
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
    return {
        "title": info.get("title", "Unknown"),
        "duration": info.get("duration", 0),
        "description": info.get("description", ""),
        "channel": info.get("channel", "Unknown"),
        "upload_date": info.get("upload_date", ""),
        "categories": info.get("categories", []),
        "tags": info.get("tags", []),
    }


def download_video(url: str, output_dir: Path, no_check_cert: bool = False) -> Path:
    """Download video in a reasonable quality for frame extraction."""
    video_path = output_dir / "video.mp4"
    if video_path.exists():
        print("  ⏭ Video already downloaded")
        return video_path

    ydl_opts = {
        "format": "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720][ext=mp4]/best",
        "outtmpl": str(video_path),
        "quiet": True,
        "no_warnings": True,
        "merge_output_format": "mp4",
    }
    if no_check_cert:
        ydl_opts["nocheckcertificate"] = True
    print("  ⬇ Downloading video...")
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])

    return video_path


# ─────────────────────────────────────────────
# 3. Transcript Extraction
# ─────────────────────────────────────────────

def get_transcript(video_id: str, lang: str = "en") -> list[dict]:
    """Get video transcript with timestamps."""
    try:
        # New API (youtube-transcript-api >= 1.0)
        ytt = YouTubeTranscriptApi()
        try:
            transcript = ytt.fetch(video_id, languages=[lang])
        except Exception:
            try:
                transcript = ytt.fetch(video_id)
            except Exception:
                # Try listing available transcripts
                transcript_list = ytt.list(video_id)
                if transcript_list:
                    first = transcript_list[0]
                    transcript = ytt.fetch(video_id, languages=[first.language_code])
                else:
                    return []

        return [{"start": s.start, "duration": s.duration, "text": s.text} for s in transcript]

    except Exception as e:
        print(f"  ⚠ Could not get transcript: {e}")
        return []


def save_transcript(entries: list[dict], output_dir: Path) -> Path:
    """Save transcript to file with timestamps."""
    path = output_dir / "raw_transcript.txt"
    with open(path, "w", encoding="utf-8") as f:
        for entry in entries:
            ts = str(timedelta(seconds=int(entry["start"])))
            f.write(f"[{ts}] {entry['text']}\n")
    return path


# ─────────────────────────────────────────────
# 4. Frame Extraction
# ─────────────────────────────────────────────

def extract_frames(video_path: Path, output_dir: Path, interval: int = 5, max_frames: int = 120) -> list[Path]:
    """Extract frames from video at regular intervals."""
    frames_dir = output_dir / "frames"
    frames_dir.mkdir(exist_ok=True)

    # Get video duration
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)],
        capture_output=True, text=True
    )
    duration = float(result.stdout.strip())
    total_possible = int(duration / interval)

    # Adjust interval if too many frames
    actual_interval = interval
    if total_possible > max_frames:
        actual_interval = int(duration / max_frames) + 1
        print(f"  ℹ Adjusted interval to {actual_interval}s to stay within {max_frames} frames")

    print(f"  🎞 Extracting frames every {actual_interval}s from {int(duration)}s video...")

    # Extract frames using ffmpeg
    subprocess.run([
        "ffmpeg", "-i", str(video_path),
        "-vf", f"fps=1/{actual_interval},scale=1280:-2",
        "-q:v", "3",
        "-y",
        str(frames_dir / "frame_%04d.jpg")
    ], capture_output=True)

    # Rename frames to include timestamps
    frame_files = sorted(frames_dir.glob("frame_*.jpg"))
    renamed = []
    for i, f in enumerate(frame_files):
        ts = i * actual_interval
        minutes = ts // 60
        seconds = ts % 60
        new_name = frames_dir / f"frame_{i:04d}_{minutes:02d}m{seconds:02d}s.jpg"
        f.rename(new_name)
        renamed.append(new_name)

    print(f"  ✅ Extracted {len(renamed)} frames")
    return renamed


# ─────────────────────────────────────────────
# 5. Scene Change Detection (Deduplication)
# ─────────────────────────────────────────────

def detect_significant_frames(frames: list[Path], threshold: float = 0.15) -> list[Path]:
    """
    Filter out near-duplicate frames by comparing consecutive frames.
    Uses ImageMagick's compare if available, otherwise keeps all frames.
    """
    if len(frames) <= 1:
        return frames

    # Check if ImageMagick is available
    has_magick = shutil.which("compare") is not None
    if not has_magick:
        print("  ℹ ImageMagick not found, keeping all frames")
        return frames

    print("  🔍 Filtering duplicate frames...")
    significant = [frames[0]]  # Always keep first frame

    for i in range(1, len(frames)):
        try:
            result = subprocess.run(
                ["compare", "-metric", "RMSE", str(frames[i-1]), str(frames[i]), "null:"],
                capture_output=True, text=True
            )
            # Parse RMSE value — appears in stderr
            rmse_text = result.stderr.strip()
            match = re.search(r'\(([\d.]+)\)', rmse_text)
            if match:
                rmse = float(match.group(1))
                if rmse > threshold:
                    significant.append(frames[i])
            else:
                significant.append(frames[i])
        except Exception:
            significant.append(frames[i])

    print(f"  ✅ {len(significant)}/{len(frames)} frames are visually distinct")
    return significant


# ─────────────────────────────────────────────
# 6. Frame Analysis with Claude Vision
# ─────────────────────────────────────────────

FRAME_ANALYSIS_PROMPT = """You are analyzing a frame from a technical YouTube tutorial video.

Examine this frame carefully and extract ALL useful information:

1. **Frame Type**: What kind of content is shown? (code_editor, terminal, browser, diagram, slides, circuit, robot_program, documentation, talking_head, other)

2. **Content Extraction**:
   - If CODE is visible: extract the EXACT code shown, including the programming language, filename if visible, and what the code does
   - If TERMINAL/CLI: extract the exact commands and their output
   - If UI/BROWSER: describe the interface, URL if visible, and what's being demonstrated
   - If DIAGRAM/ARCHITECTURE: describe the components, connections, and flow
   - If CIRCUIT/HARDWARE: identify components, connections, pin numbers, values
   - If ROBOT PROGRAM (KRL, RAPID, etc.): extract program structure, motion commands, parameters
   - If SLIDES/PRESENTATION: extract all text and key points
   - If TALKING HEAD with no useful visual: respond with just {"frame_type": "talking_head", "content": "No visual content"}

3. **Technical Details**: Note any specific tools, libraries, versions, settings, or configurations shown

4. **Step Context**: What step of the tutorial does this appear to be? What's being demonstrated?

Respond ONLY in valid JSON format:
{
  "frame_type": "code_editor|terminal|browser|diagram|slides|circuit|robot_program|talking_head|other",
  "content": "extracted content - exact code, commands, or description",
  "language": "programming language if code",
  "filename": "filename if visible",
  "tools_shown": ["list of tools/software visible"],
  "step_description": "what's being demonstrated in this frame",
  "key_details": "any important technical details, settings, configurations"
}"""


def analyze_frame_with_claude(frame_path: Path, api_key: str = None) -> dict:
    """Send a frame to Claude Vision API for analysis."""
    import urllib.request

    # Read and encode the image
    with open(frame_path, "rb") as f:
        image_data = base64.b64encode(f.read()).decode("utf-8")

    payload = {
        "model": "claude-sonnet-4-20250514",
        "max_tokens": 2000,
        "messages": [{
            "role": "user",
            "content": [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/jpeg",
                        "data": image_data
                    }
                },
                {
                    "type": "text",
                    "text": FRAME_ANALYSIS_PROMPT
                }
            ]
        }]
    }

    headers = {
        "Content-Type": "application/json",
        "x-api-key": api_key or "",
        "anthropic-version": "2023-06-01"
    }

    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read())
            text = result["content"][0]["text"]
            # Clean potential markdown wrapping
            text = re.sub(r'^```json\s*', '', text)
            text = re.sub(r'\s*```$', '', text)
            return json.loads(text)
    except Exception as e:
        return {"frame_type": "error", "content": str(e), "step_description": "Analysis failed"}


def analyze_frames_batch(frames: list[Path], output_dir: Path, api_key: str = None) -> list[dict]:
    """Analyze all frames, with progress and rate limiting."""
    analyses = []
    cache_path = output_dir / "frame_analysis.json"

    # Load cache if exists
    if cache_path.exists():
        with open(cache_path) as f:
            cached = json.load(f)
        if len(cached) == len(frames):
            print("  ⏭ Using cached frame analysis")
            return cached

    print(f"  🔬 Analyzing {len(frames)} frames with Claude Vision...")

    for i, frame in enumerate(frames):
        # Extract timestamp from filename
        ts_match = re.search(r'(\d+)m(\d+)s', frame.name)
        timestamp = f"{ts_match.group(1)}m{ts_match.group(2)}s" if ts_match else f"frame_{i}"

        print(f"    [{i+1}/{len(frames)}] Analyzing {timestamp}...", end=" ", flush=True)

        analysis = analyze_frame_with_claude(frame, api_key)
        analysis["timestamp"] = timestamp
        analysis["frame_file"] = frame.name
        analyses.append(analysis)

        print(f"→ {analysis.get('frame_type', 'unknown')}")

        # Save progress incrementally
        with open(cache_path, "w") as f:
            json.dump(analyses, f, indent=2, ensure_ascii=False)

        # Rate limiting — ~10 requests per minute to be safe
        if i < len(frames) - 1:
            time.sleep(3)

    return analyses


# ─────────────────────────────────────────────
# 7. Knowledge Synthesis
# ─────────────────────────────────────────────

def get_transcript_at_time(entries: list[dict], timestamp_str: str, window: int = 10) -> str:
    """Get transcript text around a specific timestamp."""
    match = re.search(r'(\d+)m(\d+)s', timestamp_str)
    if not match:
        return ""
    seconds = int(match.group(1)) * 60 + int(match.group(2))

    texts = []
    for entry in entries:
        if seconds - window <= entry["start"] <= seconds + window:
            texts.append(entry["text"])
    return " ".join(texts)


def synthesize_knowledge(
    video_info: dict,
    transcript_entries: list[dict],
    frame_analyses: list[dict],
    output_dir: Path
) -> Path:
    """Combine transcript and visual analysis into structured knowledge."""
    path = output_dir / "combined_knowledge.md"

    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# {video_info['title']}\n\n")
        f.write(f"**Channel:** {video_info['channel']}\n")
        f.write(f"**Duration:** {timedelta(seconds=video_info['duration'])}\n\n")
        f.write("---\n\n")

        # Group frames by type
        code_frames = [a for a in frame_analyses if a.get("frame_type") in ("code_editor", "terminal")]
        visual_frames = [a for a in frame_analyses if a.get("frame_type") in ("diagram", "circuit", "robot_program", "browser")]
        slide_frames = [a for a in frame_analyses if a.get("frame_type") == "slides"]

        # Timeline view
        f.write("## Step-by-Step Breakdown\n\n")
        current_step = None
        for analysis in frame_analyses:
            if analysis.get("frame_type") == "talking_head":
                continue
            if analysis.get("frame_type") == "error":
                continue

            step = analysis.get("step_description", "")
            ts = analysis.get("timestamp", "")

            # Get corresponding transcript
            narration = get_transcript_at_time(transcript_entries, ts)

            if step != current_step:
                f.write(f"### [{ts}] {step}\n\n")
                current_step = step

            if narration:
                f.write(f"**Narration:** {narration}\n\n")

            frame_type = analysis.get("frame_type", "")
            content = analysis.get("content", "")

            if frame_type in ("code_editor", "terminal"):
                lang = analysis.get("language", "")
                filename = analysis.get("filename", "")
                if filename:
                    f.write(f"**File:** `{filename}`\n\n")
                f.write(f"```{lang}\n{content}\n```\n\n")
            elif frame_type == "diagram":
                f.write(f"**Diagram:** {content}\n\n")
            elif frame_type == "circuit":
                f.write(f"**Circuit:** {content}\n\n")
            elif frame_type == "robot_program":
                f.write(f"**Robot Program:**\n```\n{content}\n```\n\n")
            elif frame_type == "slides":
                f.write(f"**Slide Content:** {content}\n\n")
            else:
                f.write(f"**Visual:** {content}\n\n")

            # Key details
            details = analysis.get("key_details", "")
            if details and details.lower() not in ("none", "n/a", ""):
                f.write(f"**Details:** {details}\n\n")

            tools = analysis.get("tools_shown", [])
            if tools:
                f.write(f"**Tools:** {', '.join(tools)}\n\n")

            f.write("---\n\n")

        # Code summary section
        if code_frames:
            f.write("## Code Extracted\n\n")
            for cf in code_frames:
                lang = cf.get("language", "")
                filename = cf.get("filename", "")
                content = cf.get("content", "")
                ts = cf.get("timestamp", "")
                header = filename or f"Code at {ts}"
                f.write(f"### {header}\n```{lang}\n{content}\n```\n\n")

        # Tools & technologies summary
        all_tools = set()
        for a in frame_analyses:
            for t in a.get("tools_shown", []):
                all_tools.add(t)
        if all_tools:
            f.write("## Tools & Technologies Used\n\n")
            for tool in sorted(all_tools):
                f.write(f"- {tool}\n")
            f.write("\n")

    return path


# ─────────────────────────────────────────────
# 8. Skill Generation
# ─────────────────────────────────────────────

def generate_skill(
    video_info: dict,
    transcript_entries: list[dict],
    frame_analyses: list[dict],
    output_dir: Path
) -> Path:
    """Generate a draft SKILL.md from the extracted knowledge."""
    path = output_dir / "SKILL.md"

    # Determine the domain from content
    all_tools = set()
    all_languages = set()
    frame_types = set()
    for a in frame_analyses:
        for t in a.get("tools_shown", []):
            all_tools.add(t)
        lang = a.get("language", "")
        if lang:
            all_languages.add(lang)
        frame_types.add(a.get("frame_type", ""))

    # Build step list from unique steps
    steps = []
    seen = set()
    for a in frame_analyses:
        step = a.get("step_description", "")
        if step and step not in seen and a.get("frame_type") != "talking_head":
            seen.add(step)
            steps.append(step)

    # Build code blocks
    code_blocks = []
    for a in frame_analyses:
        if a.get("frame_type") in ("code_editor", "terminal") and a.get("content"):
            code_blocks.append({
                "language": a.get("language", ""),
                "content": a.get("content", ""),
                "filename": a.get("filename", ""),
                "description": a.get("step_description", ""),
            })

    # Generate the skill
    title = video_info["title"]
    # Create a slug from the title
    slug = re.sub(r'[^a-zA-Z0-9]+', '-', title.lower()).strip('-')[:50]

    with open(path, "w", encoding="utf-8") as f:
        f.write(f"""---
name: {slug}
description: >
  Skill extracted from YouTube tutorial: "{title}" by {video_info['channel']}.
  Covers: {', '.join(sorted(all_tools)[:10]) if all_tools else 'technical tutorial content'}.
  {f"Languages: {', '.join(sorted(all_languages))}." if all_languages else ""}
  Use this skill when working on similar tasks or technologies.
---

# {title}

> Source: YouTube tutorial by {video_info['channel']}
> Duration: {timedelta(seconds=video_info['duration'])}

## Overview

This skill captures the knowledge from the tutorial video, including both the
spoken explanations and the code/configurations shown on screen.

## Prerequisites

{chr(10).join(f'- {tool}' for tool in sorted(all_tools)) if all_tools else '- See the tutorial for required tools'}

## Step-by-Step Guide

""")
        for i, step in enumerate(steps, 1):
            f.write(f"### Step {i}: {step}\n\n")
            # Find related code
            for a in frame_analyses:
                if a.get("step_description") == step:
                    if a.get("frame_type") in ("code_editor", "terminal"):
                        lang = a.get("language", "")
                        content = a.get("content", "")
                        if content:
                            f.write(f"```{lang}\n{content}\n```\n\n")
                    elif a.get("frame_type") in ("diagram", "circuit", "robot_program"):
                        f.write(f"{a.get('content', '')}\n\n")
                    # Add narration context
                    ts = a.get("timestamp", "")
                    narration = get_transcript_at_time(transcript_entries, ts)
                    if narration:
                        f.write(f"> {narration}\n\n")
            f.write("\n")

        if code_blocks:
            f.write("## Complete Code Reference\n\n")
            for cb in code_blocks:
                header = cb["filename"] or cb["description"] or "Code"
                f.write(f"### {header}\n```{cb['language']}\n{cb['content']}\n```\n\n")

        f.write("## Key Takeaways\n\n")
        f.write("- Review the step-by-step guide above for the complete workflow\n")
        f.write(f"- Tools used: {', '.join(sorted(all_tools)) if all_tools else 'see tutorial'}\n")
        if all_languages:
            f.write(f"- Programming languages: {', '.join(sorted(all_languages))}\n")
        f.write("\n")

    return path


# ─────────────────────────────────────────────
# 9. Main Pipeline
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Convert YouTube tutorials to Claude skills")
    parser.add_argument("url", help="YouTube video URL")
    parser.add_argument("--output", "-o", default="./extracted-skill", help="Output directory")
    parser.add_argument("--interval", "-i", type=int, default=15, help="Frame extraction interval in seconds")
    parser.add_argument("--max-frames", "-m", type=int, default=120, help="Maximum frames to analyze")
    parser.add_argument("--lang", "-l", default="en", help="Transcript language code")
    parser.add_argument("--api-key", "-k", default=None, help="Anthropic API key (or set ANTHROPIC_API_KEY env)")
    parser.add_argument("--skip-dedup", action="store_true", help="Skip frame deduplication")
    parser.add_argument("--skip-analysis", action="store_true", help="Skip frame analysis (extract only)")
    parser.add_argument("--no-check-cert", action="store_true", help="Skip SSL certificate verification")

    args = parser.parse_args()
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    api_key = args.api_key or os.environ.get("ANTHROPIC_API_KEY", "")

    print("=" * 60)
    print("🎬 YouTube to Skill Converter")
    print("=" * 60)

    # Step 1: Video info
    print("\n📋 Step 1/6: Getting video info...")
    video_id = extract_video_id(args.url)
    video_info = get_video_info(args.url, no_check_cert=args.no_check_cert)
    print(f"  Title: {video_info['title']}")
    print(f"  Duration: {timedelta(seconds=video_info['duration'])}")
    print(f"  Channel: {video_info['channel']}")

    # Save video info
    with open(output_dir / "video_info.json", "w") as f:
        json.dump(video_info, f, indent=2, ensure_ascii=False)

    # Step 2: Transcript
    print("\n📝 Step 2/6: Extracting transcript...")
    transcript = get_transcript(video_id, args.lang)
    if transcript:
        save_transcript(transcript, output_dir)
        print(f"  ✅ Got {len(transcript)} transcript segments")
    else:
        print("  ⚠ No transcript available — will rely on visual analysis only")

    # Step 3: Download video
    print("\n📥 Step 3/6: Downloading video...")
    video_path = download_video(args.url, output_dir, no_check_cert=args.no_check_cert)

    # Step 4: Extract frames
    print("\n🎞 Step 4/6: Extracting frames...")
    frames = extract_frames(video_path, output_dir, args.interval, args.max_frames)

    # Deduplicate frames
    if not args.skip_dedup:
        frames = detect_significant_frames(frames)

    if args.skip_analysis:
        print("\n⏭ Skipping analysis (--skip-analysis)")
        print(f"\n✅ Done! Frames saved to {output_dir / 'frames'}")
        return

    # Step 5: Analyze frames
    print("\n🔬 Step 5/6: Analyzing frames with Claude Vision...")
    if not api_key:
        print("  ⚠ No API key provided. Set ANTHROPIC_API_KEY or use --api-key")
        print("  ℹ Skipping frame analysis. Run again with an API key to analyze frames.")
        frame_analyses = []
    else:
        frame_analyses = analyze_frames_batch(frames, output_dir, api_key)

    # Step 6: Generate outputs
    print("\n📄 Step 6/6: Generating skill...")

    if frame_analyses:
        knowledge_path = synthesize_knowledge(video_info, transcript, frame_analyses, output_dir)
        print(f"  ✅ Combined knowledge: {knowledge_path}")

        skill_path = generate_skill(video_info, transcript, frame_analyses, output_dir)
        print(f"  ✅ Skill draft: {skill_path}")
    else:
        print("  ⚠ No frame analysis available — generating transcript-only skill")
        # Generate a minimal skill from transcript only
        skill_path = output_dir / "SKILL.md"
        with open(skill_path, "w") as f:
            f.write(f"---\nname: {video_info['title']}\n---\n\n")
            f.write(f"# {video_info['title']}\n\n")
            f.write("## Transcript\n\n")
            for entry in transcript:
                ts = str(timedelta(seconds=int(entry["start"])))
                f.write(f"[{ts}] {entry['text']}\n\n")

    # Cleanup — remove video file to save space
    if video_path.exists():
        video_path.unlink()
        print("  🧹 Cleaned up video file")

    print("\n" + "=" * 60)
    print("✅ DONE!")
    print(f"   Output: {output_dir}")
    print(f"   Files:")
    for f in sorted(output_dir.rglob("*")):
        if f.is_file() and "frames" not in str(f):
            print(f"     📄 {f.relative_to(output_dir)}")
    frames_count = len(list((output_dir / "frames").glob("*.jpg"))) if (output_dir / "frames").exists() else 0
    if frames_count:
        print(f"     🎞 frames/ ({frames_count} images)")
    print("=" * 60)


if __name__ == "__main__":
    main()
