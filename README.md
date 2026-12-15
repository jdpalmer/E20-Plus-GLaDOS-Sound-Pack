# E20 Plus GLaDOS Sound Pack

This is a sarcastic GLaDOS voice pack for the Midea/Eureka E20 Plus. Every stock communication was rewritten into something dryer and meaner, then spoken with GLaDOS TTS. The leftover chimes and beeps are homemade Portal-ish tones, so the robot still sounds like one character when it is not talking. The finished MP3s are in `sound/` and should match the specifications of the original sounds.

## Install

You'll need a [rooted Midea vacuum](https://valetudo.cloud/pages/installation/midea/).

**Warning:** Installation overwrites the robot's existing MP3s. Before the first
install, back them up and verify the backup completed before continuing. Keep
the backup somewhere safe; the original sounds cannot be restored from this
repository.

```bash
# Back up the original MP3s to a new local directory.
mkdir ~/vacuum-sound-backup && \
  scp -O -i ~/midea/VACUUM_HASH.id_rsa 'root@VACUUM_IP:/oem/sound/*.mp3' ~/vacuum-sound-backup/

# After verifying the backup, copy the new MP3s onto the robot.
scp -O -i ~/midea/VACUUM_HASH.id_rsa sound/*.mp3 root@VACUUM_IP:/oem/sound/
```

To restore the originals from that backup:

```bash
scp -O -i ~/midea/VACUUM_HASH.id_rsa ~/vacuum-sound-backup/*.mp3 root@VACUUM_IP:/oem/sound/
```

## Layout

| Path | Role |
|------|------|
| `database.csv` | `filename`, `original message`, `updated message` |
| `generate_tts.py` | Regenerate spoken GLaDOS MP3s from Column C |
| `sound/` | Deployable MP3s (48 kHz mono 64 kbps) |

## TTS (spoken lines)

`generate_tts.py` uses Column C of `database.csv` and generates audio via [glados.c-net.org](https://glados.c-net.org/), caches WAVs, and encodes MP3s into `sound/`. It skips placeholder rows and shares one take across identical lines. It rebuilds all selected MP3s, using cached WAVs when available.

```bash
./generate_tts.py                  # rebuild all spoken lines using cached WAVs
./generate_tts.py --force          # re-download every spoken line
./generate_tts.py 4.mp3 155.mp3    # specific files
./generate_tts.py --dry-run        # plan only
```

## SFX (chimes / beeps)

No Python script — these are plain ffmpeg lavfi tones (sine + fades + mix), not TTS. Rows marked `[sfx]` in the CSV stay non-speech. Durations match the stock clips so robot timing stays sane.

Portal-ish 3-note motif (A4 → E5 → C♯5), then variants:

| File | ~duration | Treatment |
|------|-----------|-----------|
| `14.mp3` | 1.16 s | faster / higher |
| `opps.mp3` | 1.67 s | near base |
| `34.mp3` | 1.74 s | lower / slower |
| `1.mp3` | 2.94 s | slower + echo |
| `5.mp3` | 4.02 s | slower + longer echo |
| `di.mp3` | 0.35 s | single 880 Hz beep |
| `408.mp3` | 0.38 s | double-tap 784 Hz |
| `ding.mp3` | 0.32 s | short motif tap |

## Credits

None of this happens in a vacuum (pun reluctantly intended). The spoken lines use [glados.c-net.org](https://glados.c-net.org/). A lot of the attitude, the TTS wiring, and the “make it louder” encode habit come from [padok’s Dreame GLaDOS pack](https://github.com/padok/voice_pack_dreame), which itself grew out of [Findus23’s earlier pack](https://github.com/Findus23/voice_pack_dreame) (originally 15.ai). Further back, [ccoors mapped how Dreame voice packs hang together](https://github.com/ccoors/dreame_voice_packs) so the rest of us had something to hang jokes on. Thanks to all of them.
