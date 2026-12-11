#!/usr/bin/env python3
"""Clean a meeting transcript into structured turns JSON.

Parses Teams transcript exports: Recap DOCX, .vtt caption files (content-based
detection — package fixtures ship as .txt because .vtt is not an M365 package
type), and pasted text ("Name: utterance" lines). Output is deterministic;
corrupt input exits 1 with a JSON error, never a silent empty result.
"""
import argparse
import json
import re
import sys

TIME_RE = re.compile(r"(\d{1,2}:)?\d{1,2}:\d{2}(?:[.,]\d{3})?")
SPEAKER_TIME_RE = re.compile(r"^\s*(.+?)\s{2,}(\d{1,2}:\d{2}(?::\d{2})?)\s*$")
NAME_TEXT_RE = re.compile(r"^\s*([A-Z][\w .'-]{1,30}?):\s+(.+)$")


def fmt_ts(ts):
    """Normalize '0:00' / '00:00:02.000' to 'MM:SS' or 'H:MM:SS'."""
    parts = ts.strip().split(":")
    if "." in parts[-1]:
        parts[-1] = parts[-1].split(".")[0]
    parts = [p.lstrip("0") or "0" for p in parts]
    while len(parts) < 2:
        parts.insert(0, "0")
    return ":".join(parts) if len(parts) <= 2 else ":".join([parts[0], *["%02d" % int(p) for p in parts[1:]]])


def parse_vtt2(text):
    """VTT: each cue becomes one turn. Speaker from <v> tag or 'Name:' prefix."""
    turns = []
    cue = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line == "WEBVTT" or line.startswith(("NOTE", "STYLE", "REGION")) or re.match(r"^\d+$", line):
            continue
        m = re.match(r"^([\d.:,]+)\s*-->\s*([\d.:,]+)", line)
        if m:
            cue = {"start": fmt_ts(m.group(1)), "text": "", "speaker": None}
            continue
        if not cue:
            continue
        vm = re.match(r"^<v(?:\.[\w-]+)?\s+([^>]+)>(.*)$", line)
        if vm:
            cue["speaker"], line = vm.group(1).strip(), vm.group(2).strip()
        if line:
            cue["text"] = (cue["text"] + " " + line).strip()
        # flush on blank line happens via next cue start; store last text state
        if cue["text"]:
            if not turns or turns[-1]["text"] != cue["text"]:
                turns.append(dict(cue))
    # speaker fallback from 'Name:' prefix
    for t in turns:
        if t["speaker"] is None:
            nm = NAME_TEXT_RE.match(t["text"])
            if nm:
                t["speaker"], t["text"] = nm.group(1).strip(), nm.group(2).strip()
    return turns


def parse_docx(path):
    """Teams Recap transcript DOCX: 'Speaker<spaces>0:00' paragraph then text paragraph(s)."""
    from docx import Document
    doc = Document(path)
    paras = [(p.text or "").strip() for p in doc.paragraphs]
    paras = [p for p in paras if p]
    turns = []
    i = 0
    while i < len(paras):
        m = SPEAKER_TIME_RE.match(paras[i])
        if m and i + 1 < len(paras):
            speaker, ts = m.group(1).strip(), fmt_ts(m.group(2))
            text = paras[i + 1].strip()
            if text:
                turns.append({"speaker": speaker, "start": ts, "text": text})
            i += 2
        else:
            nm = NAME_TEXT_RE.match(paras[i])
            if nm and i + 1 < len(paras):
                turns.append({"speaker": nm.group(1).strip(), "start": "", "text": nm.group(2).strip()})
                i += 2
            else:
                if turns:
                    turns[-1]["text"] += " " + paras[i]
                i += 1
    return turns


def parse_names(text):
    """Pasted 'Name: utterance' lines."""
    turns = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        nm = NAME_TEXT_RE.match(line)
        if nm:
            turns.append({"speaker": nm.group(1).strip(), "start": "", "text": nm.group(2).strip()})
        elif turns:
            turns[-1]["text"] += " " + line
        else:
            turns.append({"speaker": None, "start": "", "text": line})
    return turns


def extract(path=None, text=None):
    if path:
        with open(path, "rb") as f:
            head = f.read(2048)
        if path.endswith(".docx") or head[:2] == b"PK":
            turns = parse_docx(path)
            fmt = "docx"
        else:
            raw = open(path, encoding="utf-8", errors="replace").read()
            if raw.lstrip().startswith("WEBVTT"):
                turns = parse_vtt2(raw)
                fmt = "vtt"
            else:
                turns = parse_names(raw)
                fmt = "text"
    else:
        turns = parse_names(text)
        fmt = "text"
    speakers = sorted({t["speaker"] for t in turns if t["speaker"]})
    words = sum(len(t["text"].split()) for t in turns)
    if not turns:
        return {"error": "no turns recognized — check the transcript format "
                         "(Teams Recap DOCX, VTT captions, or 'Name: utterance' lines)"}
    return {
        "format": fmt,
        "turns": turns,
        "speakers": speakers,
        "stats": {"turns": len(turns), "words": words},
    }


def main():
    ap = argparse.ArgumentParser(description="Clean a meeting transcript into structured turns JSON.")
    ap.add_argument("--input", help="transcript file: Teams Recap DOCX, VTT (any extension), or pasted-text .txt")
    ap.add_argument("--text", help="pasted transcript text (alternative to --input)")
    ap.add_argument("--out", help="write JSON here (default: stdout)")
    args = ap.parse_args()
    if not args.input and not args.text:
        print(json.dumps({"error": "provide --input or --text"}))
        sys.exit(1)
    try:
        result = extract(path=args.input, text=args.text)
    except Exception as e:
        print(json.dumps({"error": f"could not read transcript: {type(e).__name__}: {e}"}))
        sys.exit(1)
    if "error" in result:
        print(json.dumps(result, indent=2, ensure_ascii=False))
        sys.exit(1)
    payload = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        open(args.out, "w", encoding="utf-8").write(payload)
        print(f"cleaned -> {args.out} (format={result.get('format')}, turns={result['stats']['turns']}, words={result['stats']['words']})")
    else:
        print(payload)


if __name__ == "__main__":
    main()
