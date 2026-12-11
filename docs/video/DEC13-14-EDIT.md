# 13–14 Dec re-record: narration and edit only

All QNX footage is **recorded on 8 Dec 2026 in QEMU, take 2**. Record
new narration over that footage; do not launch a guest. Keep the
recorded-footage label visible during native clips. Times below are
edit targets, not measurements or original cue timestamps.

| Edit target | Visual | Voiceover |
| --- | --- | --- |
| 0–8 s | Incident desk and recorded-footage label | A CAN driver restarted. What did the recording actually prove? |
| 8–25 s | SLM excerpt, lines 114 and 159–164 | SLM reported the original driver and then an active replacement. A new PID is evidence of replacement, not continuous service. |
| 25–43 s | Guest RX and independent host TX comparison | After replacement, five received and five transmitted frames matched byte for byte. The host receipt, not just the guest command, establishes TX arrival. |
| 43–55 s | Receipt link and scope card | This is a bounded recording in QEMU. It does not establish hardware behavior or latency. The newer F1 native run was not reached. |

Source: [8 Dec recording receipt](../acceptance/recording-20261208/RESULT.md).
Apply the [caption fixes](CAPTION-CORRECTIONS.md) to the matching original
cues. If a proof shot is unavailable, use a clearly labelled receipt card
rather than simulating a terminal run.

Import [draft proof overlays](DEC13-14-OVERLAYS.srt) into the editor only.
These are edit targets; align to the actual footage before using. They are
not transcript captions or timings measured on QNX.

### Export check

- Keep “Recorded 8 Dec 2026” visible across every cut that shows QNX.
- Check the two SLM PIDs are legible on a phone-sized preview; crop the
  existing footage or use a labelled receipt card if necessary.
- Verify the comparison shows both directions and does not imply live
  traffic, uninterrupted service, or F1 execution.
- Export a review copy only. Do not upload or replace the existing video.

### Review-copy description (not posted)

New narration over existing CANopy footage recorded on 8 December 2026
on QNX 8 in QEMU. The recording shows an SLM replacement driver and a
bounded comparison of five RX and five TX frames. It does not show the
newer F1 native run, which was not reached.

Send the review export with the caption track and receipt link. Keep
narration pickup dates separate from the date of the QNX footage.

### Editor proof cards

If a terminal shot is unreadable, use a card labelled **Receipt excerpt —
recorded 8 Dec 2026**:

- **SLM replacement:** original PID 278546 → replacement PID 331794.
  Evidence: serial excerpt lines 114 and 159–164.
- **Frame comparison:** 5 RX + 5 TX matched in order, byte for byte.
  Evidence: independent traffic record linked from the receipt.

Keep the cards visually distinct from terminal footage. Neither card
represents a new run or demonstrates continuous availability.

Editor files: [narration](DEC13-14-VOICEOVER.txt), [proof overlays](DEC13-14-OVERLAYS.srt), and [caption corrections](CAPTION-CORRECTIONS.md). Use the overlays only over the existing 8 Dec recording. For the review export, leave the source dates visible on any receipt cards as well as on terminal shots.

### Short cut (existing footage only)

For a 20-second review clip, use the recorded-footage label from the first
frame, then cut from the SLM replacement card to the 5 RX / 5 TX comparison.
End with the receipt link and “F1 native not reached.” Omit the clip rather
than substituting a terminal recreation for unavailable source footage.

### Audio pickup check

Read “five received, five transmitted” aloud rather than relying on the
RX/TX labels. Leave a beat for viewers to read both SLM PIDs. If you
shorten a pause or cut between evidence shots, do not narrate elapsed
recovery time. Keep the 8 Dec recording date on screen through those cuts.
