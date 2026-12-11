# Transcript formats: getting the transcript out of Teams, then parsing it

## How to export a transcript from Teams (share this with stuck users)

1. **Recap download (most common).** Open the meeting in Teams → the meeting
   entry → **Recap** → **Transcripts** → download. Teams hands you a **.docx**
   with speaker lines and timestamped paragraphs.
2. **.vtt from the recording.** If the meeting was recorded, the transcript sits
   beside the recording in OneDrive/SharePoint (**Recordings** folder) as a
   **.vtt** caption file — download it from there.
3. **Graph API (admins/pro-code).** `GET /communications/onlineMeetings/.../transcripts`
   returns .vtt content — for tenant-scale automation, not for daily use.
4. **Paste.** Copy the transcript text straight into the chat — the skill's
   parser handles `Name: utterance` lines.

Voice-profile enrollment (Teams voice recognition) puts real names in the
transcript; without it speakers appear as "Speaker 1", "Speaker 2" — say so in
the minutes rather than guessing names from context.

## Format quirks the cleaning script handles

- **Recap DOCX**: speaker line (`Name<spaces>0:00`) followed by text paragraph(s).
- **VTT**: `WEBVTT` header, `00:00:02.000 --> 00:00:08.000` cues, speakers as
  `<v Name>` tags (Graph exports) or `Name:` prefixes. Cue text may wrap across
  lines. Note: `.vtt` is not an M365 package type — the skill parses VTT content
  from any file extension.
- **Pasted text**: `Name: utterance` lines; continuation lines join the previous turn.
- **Unattributed turns** are kept with `speaker: null` — the skill marks them
  unattributed in minutes; it never guesses.

## Token economy

A 45-minute meeting is 6–10k tokens of transcript. The cleaning script outputs
`turns.json` so the model reads structured sections — for long meetings, extract
per section and merge, rather than one read.
