"""Microsoft Word for ppp guide --word: update the table of contents and the other fields, save the file, and on
Windows draw every page as Word lays it out, so the agent sees the pages without a Word script of its own.

On Windows a hidden Word runs through COM. A hidden Word can wait for a dialog nobody sees: on the company computer
ExportAsFixedFormat hung, once for 53 minutes, and left a hidden Word that held the file (GEN-20261201-WIN-02). So the
script turns dialogs and macros off, names the process of its own Word and reports each step it finishes; when no step
follows for WORD_IDLE seconds, ppp ends that one Word and no other. The pages come from the layout itself
(Page.EnhMetaFileBits, one metafile per page), not from a PDF export; the child word_pages.py turns them into pictures.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import NamedTuple

from .project import ToolError

WORD_IDLE = 180  # seconds without a step from Word before ppp ends it; a step per page lets a long document take its time

WORD_MAC = """on run argv
	set docName to item 1 of argv
	tell application "Microsoft Word"
		set d to document docName
		set pageCount to missing value
		repeat 60 times -- a large document is still loading when it shows up
			try
				set pageCount to compute statistics d statistic statistic pages
				exit repeat
			on error
				delay 2
			end try
		end repeat
		if pageCount is missing value then error docName & " did not finish loading"
		try
			set fieldList to (get fields of d)
		on error
			set fieldList to {} -- a document without fields in its text
		end try
		repeat with f in fieldList
			update field f
		end repeat
		set pageCount to compute statistics d statistic statistic pages
		save d
		close d saving no
		return pageCount
	end tell
end run"""

# The file comes by environment: powershell -Command passes no further arguments to $args (user, 2026-11-05).
# Its own Word is the one WINWORD process that appeared with New-Object; with none or several new ones it says "pid ?"
# and ppp ends nothing. Fields are saved before the pages are drawn: a failed drawing leaves updated fields. Header
# and footer fields come after the last layout, and a first pass over the pages finishes the layout of each: drawn at
# once, page 2 of 4 said "of 3" in its footer (tried 01.12. on this computer).
WORD_WINDOWS = r"""$ErrorActionPreference = 'Stop'
function Say([string]$line) { Add-Content -LiteralPath $env:PPP_WORD_STATUS -Value $line -Encoding UTF8 }
$before = @(Get-Process WINWORD -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })
$word = New-Object -ComObject Word.Application
$new = @(Get-Process WINWORD -ErrorAction SilentlyContinue | Where-Object { $before -notcontains $_.Id } | ForEach-Object { $_.Id })
if ($new.Count -eq 1) { Say "pid $($new[0])" } else { Say 'pid ?' }
$doc = $null
try {
  $word.Visible = $false
  $word.DisplayAlerts = 0
  $word.AutomationSecurity = 3
  $doc = $word.Documents.Open($env:PPP_WORD_FILE, $false, $false, $false)
  Say 'opened'
  foreach ($toc in $doc.TablesOfContents) { $toc.Update() }
  [void]$doc.Fields.Update()
  $doc.ActiveWindow.View.Type = 3
  $doc.Repaginate()
  foreach ($toc in $doc.TablesOfContents) { $toc.UpdatePageNumbers() }
  $doc.Repaginate()
  foreach ($section in $doc.Sections) {
    foreach ($part in $section.Headers) { [void]$part.Range.Fields.Update() }
    foreach ($part in $section.Footers) { [void]$part.Range.Fields.Update() }
  }
  Say 'fields'
  $pages = $doc.ComputeStatistics(2)
  $doc.Save()
  Say "pages $pages"
  if ($env:PPP_WORD_PAGES) {
    try {
      $all = $doc.ActiveWindow.Panes.Item(1).Pages
      Say "drawn $($all.Count)"
      for ($i = 1; $i -le $all.Count; $i++) { [void]$all.Item($i).EnhMetaFileBits; Say "laid out $i" }
      for ($i = 1; $i -le $all.Count; $i++) {
        $file = Join-Path $env:PPP_WORD_PAGES ('page-{0:D3}.emf' -f $i)
        [IO.File]::WriteAllBytes($file, [byte[]]$all.Item($i).EnhMetaFileBits)
        Say "page $i"
      }
    } catch { Say "nodraw $($_.Exception.Message)" }
  }
  Write-Output $pages
} finally {
  if ($doc) { $doc.Close(0) }
  $word.Quit()
}"""

OLD_PAGES = ("page-*.emf", "page-*.png", "overview-*.png")


class Result(NamedTuple):
    pages: int        # pages after Word updated the fields
    drawn: int        # metafiles in the pages folder, 0 without
    note: str = ""    # why there are no page pictures


def _lines(status: Path) -> list[str]:
    try:
        return [line.strip() for line in status.read_text(encoding="utf-8-sig", errors="replace").splitlines() if line.strip()]
    except OSError:
        return []


def _value(lines: list[str], key: str) -> str:
    return next((line[len(key) + 1:] for line in reversed(lines) if line.startswith(key + " ")), "")


def _end_word(pid: str) -> bool:
    """End the hidden Word with this process ID, and only if that process still is a Word."""
    if not pid.isdigit():
        return False
    proc = subprocess.run(["taskkill", "/F", "/FI", f"PID eq {pid}", "/FI", "IMAGENAME eq WINWORD.EXE"],
                          capture_output=True, text=True)
    return proc.returncode == 0


def _windows(target: Path, pages: Path | None, idle: float = WORD_IDLE) -> tuple[subprocess.Popen, str, list[str]]:
    with tempfile.TemporaryDirectory(prefix="ppp-word-", ignore_cleanup_errors=True) as tmp:
        status, out, err = Path(tmp) / "status.txt", Path(tmp) / "out.txt", Path(tmp) / "err.txt"
        env = {**os.environ, "PPP_WORD_FILE": str(target), "PPP_WORD_STATUS": str(status),
               "PPP_WORD_PAGES": str(pages) if pages else ""}
        with open(out, "wb") as o, open(err, "wb") as e:
            proc = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", WORD_WINDOWS],
                                    env=env, stdout=o, stderr=e)
            seen, since = [], time.monotonic()
            while proc.poll() is None:
                lines = _lines(status)
                if lines != seen:
                    seen, since = lines, time.monotonic()
                elif time.monotonic() - since > idle:
                    pid = _value(seen, "pid")
                    ended = _end_word(pid)
                    proc.kill()
                    proc.wait()
                    step = seen[-1] if len(seen) > 1 else "start"
                    if ended:
                        raise ToolError(f"Word gave no sign for {idle:.0f} s after '{step}'; ppp ended its Word (process "
                                        f"{pid}), {target.name} is free again. Run the command once more; if Word hangs "
                                        "again, the user opens the file in Word and looks for a dialog.")
                    raise ToolError(f"Word gave no sign for {idle:.0f} s after '{step}'. ppp could not tell its own Word "
                                    "from another one and ended none: a hidden WINWORD.EXE may still hold "
                                    f"{target.name}. Ask the user to end it in the Task Manager, then run the command again.")
                time.sleep(0.5)
        lines = _lines(status)
        text = (err.read_text(encoding="utf-8", errors="replace") or out.read_text(encoding="utf-8", errors="replace")).strip()
    return proc, text, lines


def clear_pages(folder: Path) -> None:
    """Remove the pictures of an earlier run, and nothing else in the folder."""
    if folder.is_dir():
        for pattern in OLD_PAGES:
            for old in folder.glob(pattern):
                old.unlink()


def update(target: Path, pages: Path | None = None) -> Result:
    """Open the built file in Word, update table of contents and the other fields, save it: a reader then sees page
    numbers without pressing F9 first. On Windows with pages, also draw each page into that folder as page-NNN.emf.
    Word picks up fonts installed while it runs only after a restart."""
    name = target.name
    try:
        if sys.platform == "darwin":
            # opened through Launch Services, Word's sandbox may write the file; an AppleScript open is refused
            subprocess.run(["open", "-a", "Microsoft Word", str(target)], check=True, capture_output=True)
            for _ in range(60):
                names = subprocess.run(["osascript", "-e", 'tell application "Microsoft Word" to get name of documents'],
                                       capture_output=True, text=True).stdout
                if name in names:
                    break
                time.sleep(1)
            else:
                raise ToolError(f"Word did not open {name} within a minute")
            time.sleep(2)  # the document finishes its layout before the fields count pages
            proc = subprocess.run(["osascript", "-", name], input=WORD_MAC, capture_output=True, text=True, timeout=600)
            if proc.returncode:
                raise ToolError(f"Word could not update {name}: {(proc.stderr or proc.stdout).strip()}")
            count = int(proc.stdout.strip() or 0)
            print(f"{name}: fields updated in Word, {count} pages", flush=True)
            return Result(count, 0, "page pictures come from Word on Windows only; on macOS look at the pages in Word")
        if sys.platform != "win32":
            raise ToolError("--word needs Microsoft Word on macOS or Windows")
        if pages:
            pages.mkdir(parents=True, exist_ok=True)
            clear_pages(pages)
        proc, text, lines = _windows(target, pages)
    except (OSError, subprocess.SubprocessError, ValueError) as ex:
        raise ToolError(f"Word could not update {name}: {ex}")
    if proc.returncode:
        raise ToolError(f"Word could not update {name}: {text}")
    count = int(_value(lines, "pages") or 0)
    print(f"{name}: fields updated in Word, {count} pages", flush=True)
    drawn = len(list(pages.glob("page-*.emf"))) if pages else 0
    note = _value(lines, "nodraw")
    return Result(count, drawn, f"Word drew no pages: {note}" if note else "")
