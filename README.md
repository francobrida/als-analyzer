# als-analyzer

**Know what an Ableton Live session needs before you open it.** Right-click an `.als`, get a report.

![HTML report generated from a synthetic session](docs/report.png)

## Why

Opening a large session just to find out it is missing a plugin or a sample is slow and annoying. `als-analyzer` answers the practical questions up front, without launching Live:

- **Which third-party plugins does it need?** VST2/VST3, per track and as a unique list, so you know what to install or whether you can collaborate on it.
- **Which samples live outside the project folder?** Including the ones inside Drum Racks. Those are the ones at risk when the session is moved, shared or archived.
- **What is it?** Live version, BPM, track counts by type, return tracks.

## Simple on purpose

This is a small tool that does one job. It reads a file and tells you what is in it.

- **Nothing to set up around Live.** Live can be closed. No Remote Script, no server, no account, no network.
- **One step to use.** A right-click on Windows, or one command.
- **Read-only.** It never writes to the `.als`, so it is safe to point at your only copy.
- **Portable report.** A single HTML file with no JavaScript that works offline.
- **Light.** Python with two runtime dependencies: [defusedxml](https://pypi.org/project/defusedxml/) and [rich](https://pypi.org/project/rich/).

Out of scope by design: controlling a running Live set and analyzing audio.

## Engineering notes

- **Untrusted input.** An `.als` is XML from anywhere, so it is parsed with `defusedxml`, and names are escaped in the HTML report.
- **Tolerant parser.** Missing tags (other Live versions) become warnings instead of crashes.
- **One place knows the XML.** `parser.py` turns the file into frozen dataclasses; everything else works on those.
- **Pluggable checks.** Analyzers are discovered automatically, and if one fails the others still run.
- **Tested on synthetic sessions** with `pytest`, and checked against one real Live 12.4.3 session.

## Install

```bash
pip install -e ".[dev]"
```

Requires Python 3.10+. Accepts gzip-compressed `.als` and plain XML.

## Usage

### Right-click on Windows

```bash
python -m als_analyzer.context_menu install     # adds "Analyze with als-analyzer" to .als files
python -m als_analyzer.context_menu uninstall
```

Per-user (no admin). The report opens in your browser with no console window. On Windows 11 it is under "Show more options". Errors are not shown in this mode; run the command line to see them.

### Command line

```bash
als-analyzer path/to/session.als
als-analyzer path/to/session.als --json
als-analyzer path/to/session.als --sections-track "ARRANGE"
als-analyzer path/to/session.als --open            # HTML report in your browser
als-analyzer path/to/session.als --html report.html
```

| Option | Meaning |
| --- | --- |
| `--json` | Print JSON instead of the terminal report. |
| `--html FILE` | Write the HTML report to a file (light/dark theme). |
| `--open` | Open the HTML report in the browser. Uses a temp file unless `--html` is also given. |
| `--sections-track NAME` | MIDI track whose clips define the sections when the session has no locators (default `ARRANGE`). |

Exit code is `1` if the file cannot be read or is not a Live set.

### Example output

Excerpt for the synthetic session used in the tests (no real project data):

```
demo.als

inventory
  • Created with Ableton Live 12.4.3
  • Tempo: 133 BPM
  • Tracks: 2 audio, 1 MIDI, 1 groups
  • Return tracks: 1
  • Sections: 2 (INTRO, DROP)

dependencies
  ! [Kick] 1 sample(s) outside the project folder: C:/Samples/kick_Amin.wav

plugins
  • 2 third-party plugin(s) needed: Serum (VST3), Sylenth1 (VST2)
  • [Kick] Serum (VST3)
  • [Hat] Sylenth1 (VST2)
```

`•` is informational, `!` is a warning.

## Analyzers

**Stable.** These report what is stored in the file, with little or no interpretation.

| Analyzer | What it reports |
| --- | --- |
| `plugins` | Third-party plugins (VST2/VST3), per track and in total. |
| `dependencies` | Samples outside the project folder (the `... Project` folder containing the `.als`). Long lists are summarised by folder; `--json` has every path. |
| `inventory` | Live version, BPM, track counts by type, returns, sections. |

**Work in progress.** These rely on heuristics, so treat their output as a hint, not a fact.

| Analyzer | What it reports |
| --- | --- |
| `sections` | Sections from locators or, if there are none, from the clips of a guide MIDI track. Bars assume 4/4. |
| `density` | Per section, how many tracks have active clips sounding, as a section × track table. |
| `key` | Key estimated from sample file names (`G#min`, `Amin`, `_A.wav`, `BPhrygian`; ignores `D#2`-style note + octave) plus the clip's transposition. Warns about tracks with several keys and tracks that clash with the session key. **Always an estimate.** |
| `routing` | Buses (tracks that receive other tracks) and tracks going straight to Main when most go through a bus. |
| `cleanup` | Disabled clips, empty tracks with devices loaded, tracks never renamed. |

## Architecture

```
src/als_analyzer/
├── model.py         # frozen dataclasses: Session, Track, Clip, Device, Section, Finding
├── parser.py        # .als -> model; the only module that knows the XML
├── analyzers/       # one module per check: NAME + analyze(session) -> list[Finding]
├── report.py        # terminal (rich) and JSON output
├── report_html.py   # self-contained HTML report
├── context_menu.py  # Windows right-click entry
└── cli.py
```

To add a check, create `analyzers/my_check.py`:

```python
from ..model import Finding, Session

NAME = "my_check"
ORDER = 50  # optional, lower runs (and prints) first


def analyze(session: Session) -> list[Finding]:
    return [Finding(NAME, "info", "hello")]
```

A `Finding` has a severity (`info` / `warning`), a message, an optional track and an optional `data` payload (the `density` table and the full `dependencies` paths travel there and appear in the JSON output). If an analyzer raises, it is reported as a warning.

## Known limits

- `plugins` and `dependencies` search each whole track. Checked on a real session: Arrangement clips, take lanes and Simpler samples inside a Drum Rack. Plugins inside racks and Session view clips are covered by synthetic tests only.
- Files that a third-party plugin loads on its own (its internal samples or presets) are not visible.
- Audio Unit (macOS) plugins have not been tested against a real session.
- The `sections`, `density`, `key`, `routing` and `cleanup` analyzers only read the main Arrangement lane and each track's top-level devices.
- It does not check whether the plugins are installed or the sample files exist on your machine.
- If the `.als` was copied out of its `... Project` folder, the project folder is inferred from the sample paths.
- Assumes 4/4 when converting beats to bars.
- Key detection reads names only; it cannot hear the audio. Chord names such as `Am7` are not recognised.
- Transposition is applied only to warped clips; fine-tune cents are ignored.

## Development

```bash
pytest
```

Tests build minimal synthetic sessions (`tests/factory.py`); no real sessions are committed. To try your own, put them in `local_sessions/`, which is git-ignored because real sessions contain absolute paths from your machine.

## License

[MIT](LICENSE)
