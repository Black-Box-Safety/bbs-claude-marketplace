# Quote-desk buyer context, two events:
#   SessionStart  cwd inside the desk tree: put that buyer's newest quote-log rows and open FLAGS
#                 entries in front of Claude before the first prompt. Separately, on any SessionStart
#                 whose cwd exists, whether or not it is inside a desk tree, if the desk registry
#                 could not be read (not found, unreadable, invalid JSON, schema error), one final
#                 line says so and that only the built-in California desk is active. This is the only
#                 hook that reports a broken registry; the others silently use the California desk.
#   PostToolUse   first Write/Edit inside a dated deal folder (<Agency>/<Buyer>/<Item M.D.YY>/ or
#                 <Agency>/<Institution>/<Buyer>/<Item M.D.YY>/): the same rows and flags, the
#                 buyer's CLAUDE.md / quote-log.md / FLAGS.md named as the files to keep current,
#                 and the buyer's quote-log rows older than 30 days with no final outcome listed
#                 for close-out. Once per buyer per session (temp-dir marker keyed on session_id).
#                 Also, on the first Read, Write or Edit under a buyer's folder, that buyer's
#                 LEARNED.md chain from desk-memory.ps1's Get-MemoryFirstTouch, dot-sourced into this
#                 same process so a tool call never starts a second interpreter. desk-memory.ps1 is
#                 loaded only when the path is inside the tree.
#
# The PowerShell half of desk-context.py: same output on every input, proven by
# hooks/tests/parity.py. Change both or neither (invariant 3).
# SessionStart prints plain text; PostToolUse prints hookSpecificOutput JSON. Silent when the
# folder shape is unclear or nothing relevant is found. Always exits 0. BBS_TODAY=YYYY-MM-DD pins
# "today" for the tests.

$ErrorActionPreference = 'SilentlyContinue'
$utf8 = New-Object System.Text.UTF8Encoding($false)
. (Join-Path $PSScriptRoot '..\scripts\Desks.ps1')
$BUYER_FILES = @('CLAUDE.md', 'quote-log.md', 'FLAGS.md')
# Absolute paths, because a rep session's Bash has no CLAUDE_PLUGIN_ROOT to resolve them from.
$SCRIPTS_DIR = Join-Path (Split-Path $PSScriptRoot -Parent) 'scripts'
$QUOTE_LOG_PY = Join-Path $SCRIPTS_DIR 'quote_log.py'
$RFQ_RECORD_PY = Join-Path $SCRIPTS_DIR 'rfq_record.py'
$STALE_DAYS = 30
# The final outcomes, in the order of rfq_record.OUTCOMES (scripts/rfq_record.py), the one source;
# hooks/tests/parity.py fails if this list drifts from it.
$FINAL_OUTCOMES = @('won', 'lost', 'no answer', 'no bid', 'cancelled')
$DEAL_START = '^\s*[0-9]{1,2}\.[0-9]{1,2}\.(?:[0-9]{2}|[0-9]{4})(?![0-9])'
$DEAL_END = '[ _-][0-9]{1,2}\.[0-9]{1,2}\.(?:[0-9]{2}|[0-9]{4})\s*$'
$DEAL_ISO = '[ _-][0-9]{4}-[0-9]{2}-[0-9]{2}\s*$'
$ISO = '^([0-9]{4})-([0-9]{1,2})-([0-9]{1,2})$'
$MDY = '^([0-9]{1,2})[./]([0-9]{1,2})[./]([0-9]{2}|[0-9]{4})$'
$DATE_TOKEN = '(?<![0-9])([0-9]{4}-[0-9]{2}-[0-9]{2}|[0-9]{1,2}\.[0-9]{1,2}\.(?:[0-9]{2}|[0-9]{4}))(?![0-9])'
$ICASE = [System.Text.RegularExpressions.RegexOptions]::IgnoreCase

function Split-Lines([string]$text) {
  $parts = [regex]::Split($text, "\r\n|\n|\r")
  if ($parts.Count -gt 0 -and $parts[$parts.Count - 1] -eq '') {
    if ($parts.Count -eq 1) { return @() }
    return @($parts[0..($parts.Count - 2)])
  }
  return @($parts)
}

function Read-Text([string]$path) {
  return [System.IO.File]::ReadAllText($path, $utf8)
}

function Get-Cells([string]$line) {
  $t = $line.Trim()
  if (-not $t.StartsWith('|')) { return $null }
  $t = $t.Substring(1)
  if ($t.EndsWith('|')) { $t = $t.Substring(0, $t.Length - 1) }
  $out = @()
  foreach ($c in $t.Split('|')) { $out += $c.Trim() }
  return , $out
}

function Parse-Date([string]$s) {
  $m = [regex]::Match($s, $ISO)
  if ($m.Success) {
    $y = [int]$m.Groups[1].Value; $mo = [int]$m.Groups[2].Value; $d = [int]$m.Groups[3].Value
  } else {
    $m = [regex]::Match($s, $MDY)
    if (-not $m.Success) { return $null }
    $mo = [int]$m.Groups[1].Value; $d = [int]$m.Groups[2].Value; $y = [int]$m.Groups[3].Value
    if ($m.Groups[3].Value.Length -eq 2) { $y += 2000 }
  }
  if ($y -lt 1 -or $y -gt 9999 -or $mo -lt 1 -or $mo -gt 12 -or $d -lt 1 -or $d -gt [DateTime]::DaysInMonth($y, $mo)) { return $null }
  return , @($y, $mo, $d)
}

function Date-Key($t) { return [long]$t[0] * 10000 + [long]$t[1] * 100 + [long]$t[2] }

function Day-Number($t) {
  $dt = New-Object DateTime -ArgumentList @([int]$t[0], [int]$t[1], [int]$t[2])
  return [long][math]::Floor($dt.Ticks / 864000000000)
}

function Today-Number {
  $raw = $env:BBS_TODAY
  if ($raw) { $t = Parse-Date $raw; if ($t) { return Day-Number $t } }
  $n = Get-Date
  return Day-Number @($n.Year, $n.Month, $n.Day)
}

function Get-LogRows([string[]]$lines) {
  $script:logHeader = $null
  $rows = @()
  $hist = $false
  for ($i = 0; $i -lt $lines.Count; $i++) {
    $l = $lines[$i]
    if ($l.Trim() -ceq '## History') { $hist = $true; continue }
    $c = Get-Cells $l
    if ($null -eq $c) { continue }
    if ([regex]::IsMatch($l.Trim(), '^\|[\s:|-]+$') -or $c[0] -eq '') { continue }
    if ($c[0].ToLowerInvariant() -eq 'date') {
      if ($null -eq $script:logHeader) { $script:logHeader = $l }
      continue
    }
    $d = Parse-Date $c[0]
    $k = 0
    if ($d) { $k = Date-Key $d }
    $rows += [pscustomobject]@{ Idx = $i; Line = $l; Cells = $c; D = $d; Key = [long]$k; Hist = $hist }
  }
  return , $rows
}

function Get-Recent($rows, [int]$n) {
  $sorted = @($rows | Sort-Object -Property @{ Expression = { $_.Key * 1000000 + (999999 - $_.Idx) }; Descending = $true })
  if ($sorted.Count -gt $n) { return @($sorted[0..($n - 1)]) }
  return $sorted
}

function Get-Stale($rows) {
  $now = Today-Number
  $out = @()
  # A hand row under ## History whose Quote # is also in the rebuilt table is that deal's old
  # copy: its outcome is recorded in the RFQ.md, so it is not listed twice.
  $rebuilt = New-Object 'System.Collections.Generic.HashSet[string]' ([System.StringComparer]::Ordinal)
  foreach ($r in $rows) { if (-not $r.Hist -and $r.Cells.Count -gt 2) { [void]$rebuilt.Add($r.Cells[2]) } }
  foreach ($r in $rows) {
    if ($null -eq $r.D) { continue }
    if (($now - (Day-Number $r.D)) -le $STALE_DAYS) { continue }
    if ($r.Hist -and $r.Cells.Count -gt 2 -and @('', [string][char]0x2014, '-') -notcontains $r.Cells[2] -and $rebuilt.Contains($r.Cells[2])) { continue }
    $outcome = ''
    if ($r.Cells.Count -gt 5) { $outcome = [regex]::Replace($r.Cells[5], '^[`*_ ]+', '') }
    if ([regex]::IsMatch($outcome, "^($($FINAL_OUTCOMES -join '|'))\b", $ICASE) -or $outcome.ToLowerInvariant().Contains('[flag')) { continue }
    $out += $r
  }
  return @($out | Sort-Object -Property @{ Expression = { $_.Key * 1000000 + $_.Idx } })
}

function Get-FlagEntries([string[]]$lines, [int]$n) {
  $ents = @()
  for ($i = 0; $i -lt $lines.Count; $i++) {
    $l = $lines[$i]
    $c = Get-Cells $l
    $d = $null
    if ($null -ne $c) {
      if ([regex]::IsMatch($l.Trim(), '^\|[\s:|-]+$') -or $c[0] -eq '') { continue }
      $d = Parse-Date $c[0]
      if ($null -eq $d) { continue }
      if ([regex]::IsMatch($c[$c.Count - 1], '^(closed|resolved)\b', $ICASE)) { continue }
    } else {
      $m = [regex]::Match($l, '^\s*[-*]\s+(.*)$')
      if (-not $m.Success) { continue }
      $body = $m.Groups[1].Value
      if ([regex]::IsMatch($body, '^(\[x\]|~~|closed\b|resolved\b)', $ICASE)) { continue }
      $t = [regex]::Match($body, $DATE_TOKEN)
      if ($t.Success) { $d = Parse-Date $t.Groups[1].Value }
    }
    $k = 0
    if ($d) { $k = Date-Key $d }
    $ents += [pscustomobject]@{ Sort = [long]$k * 1000000 + $i; Line = $l }
  }
  $sorted = @($ents | Sort-Object -Property @{ Expression = { $_.Sort }; Descending = $true })
  if ($sorted.Count -gt $n) { $sorted = @($sorted[0..($n - 1)]) }
  return @($sorted | ForEach-Object { $_.Line })
}

function Get-PrecedentBlock([string]$path) {
  $rows = Get-LogRows (Split-Lines (Read-Text $path))
  $header = $script:logHeader
  $pick = @(Get-Recent $rows 12)
  $out = @("PRECEDENT -- $path (newest first; cite these before pricing):")
  if ($null -ne $header -and $pick.Count -gt 0) { $out += $header }
  foreach ($r in $pick) { $out += $r.Line }
  return $out
}

function Get-FlagsBlock([string]$path) {
  $ents = @(Get-FlagEntries (Split-Lines (Read-Text $path)) 5)
  if ($ents.Count -eq 0) { return @() }
  return @("OPEN FLAGS -- $path (latest; do not repeat these mistakes):") + $ents
}

function Get-SessionStart([string]$d, $desks) {
  if ($null -eq (Find-BbsDeskRoot -Path $d -Desks $desks)) { return @() }
  $out = @()
  for ($i = 0; $i -lt 5 -and $d; $i++) {
    $ql = Join-Path $d 'quote-log.md'
    $fl = Join-Path $d 'FLAGS.md'
    if (Test-Path -LiteralPath $ql) { $out += Get-PrecedentBlock $ql }
    if (Test-Path -LiteralPath $fl) { $out += Get-FlagsBlock $fl }
    if ($out.Count -gt 0) { break }
    $parent = Split-Path -Parent $d
    if ($parent -eq $d) { break }
    $d = $parent
  }
  return $out
}

function Get-RegistryErrorLine([string]$err) {
  # The one line SessionStart adds when the desk registry could not be read. The two loaders word
  # their messages differently (parser text, schema detail), so only "<file> <kind>" is kept, with
  # kind one of: not found, unreadable, invalid JSON, schema error.
  $reason = $err
  $tail = '; using built-in fallback'
  if ($reason.EndsWith($tail, [StringComparison]::Ordinal)) { $reason = $reason.Substring(0, $reason.Length - $tail.Length) }
  $reason = [regex]::Replace($reason, '(?s)^(.*? (?:not found|unreadable|invalid JSON|schema error)).*$', '$1')
  return "bbs-sales: the desk registry could not be read ($reason); only the built-in California desk is active."
}

function Find-Buyer([string]$path, $desks) {
  $end = -1
  $desk = $null
  foreach ($m in @(Find-BbsDeskRootAll -Path $path -Desks $desks)) {
    $a = $m.Start; $b = $m.End
    if (($a -eq 0 -or '/\'.IndexOf($path[$a - 1]) -ge 0) -and $b -lt $path.Length -and '/\'.IndexOf($path[$b]) -ge 0) { $end = $b; $desk = $m.Desk; break }
  }
  if ($end -lt 0) { return $null }
  $lo = [int]$desk.deal_depth[0]
  $hi = [int]$desk.deal_depth[1]
  $sep = [string]$path[$end]
  $comps = @([regex]::Split($path.Substring($end + 1), '[\\/]+') | Where-Object { $_ -ne '' })
  if ($comps.Count -lt ($lo + 2)) { return $null }
  foreach ($c in $comps) { if ($c.StartsWith('.')) { return $null } }
  $j = -1
  for ($k = 0; $k -lt $comps.Count - 1; $k++) {
    $c = $comps[$k]
    if ([regex]::IsMatch($c, $DEAL_START) -or [regex]::IsMatch($c, $DEAL_END) -or [regex]::IsMatch($c, $DEAL_ISO)) { $j = $k; break }
  }
  if ($j -lt $lo -or $j -gt $hi) { return $null }
  $buyerDir = $path.Substring(0, $end) + $sep + ($comps[0..($j - 1)] -join $sep)
  if (-not (Test-Path -LiteralPath $buyerDir -PathType Container)) { return $null }
  $have = $false
  foreach ($f in $BUYER_FILES) { if (Test-Path -LiteralPath (Join-Path $buyerDir $f) -PathType Leaf) { $have = $true } }
  if (-not $have) {
    foreach ($e in @(Get-ChildItem -LiteralPath $buyerDir -Force)) {
      if (-not $e.PSIsContainer) { continue }
      foreach ($f in @('CLAUDE.md', 'quote-log.md')) {
        if (Test-Path -LiteralPath (Join-Path $e.FullName $f) -PathType Leaf) { return $null }
      }
    }
  }
  return [pscustomobject]@{ Dir = $buyerDir; Rel = ($comps[0..($j - 1)] -join '/'); Deal = $comps[$j] }
}

function Get-Safe([string]$s) { return [regex]::Replace($s, '[^A-Za-z0-9]+', '-') }

function Get-FirstWrite($h, $desks) {
  $ti = $h.tool_input
  $p = $null
  if ($null -ne $ti) { $p = $ti.file_path }
  if (-not ($p -is [string]) -or [string]::IsNullOrWhiteSpace($p)) { return @() }
  $loc = Find-Buyer $p $desks
  if ($null -eq $loc) { return @() }
  $buyerDir = $loc.Dir

  $sid = $h.session_id
  $marker = $null
  if (($sid -is [string]) -and -not [string]::IsNullOrWhiteSpace($sid)) {
    $marker = Join-Path (Join-Path ([System.IO.Path]::GetTempPath()) 'bbs-desk-buyer') ((Get-Safe $sid) + '--' + (Get-Safe $loc.Rel))
    if (Test-Path -LiteralPath $marker) { return @() }
  }

  $out = @("BUYER DESK -- first write in $($loc.Deal) for $($loc.Rel) (once per session). Keep this buyer's files current in ${buyerDir}:",
           "  CLAUDE.md -- how they buy, what we learned (add a line only when something surprised you)",
           "  quote-log.md -- rebuilt from each deal's RFQ.md by $QUOTE_LOG_PY; record outcomes in RFQ.md with $RFQ_RECORD_PY",
           "  FLAGS.md -- one entry for anything that went wrong, caught before send or not")
  $missing = @()
  foreach ($f in $BUYER_FILES) { if (-not (Test-Path -LiteralPath (Join-Path $buyerDir $f) -PathType Leaf)) { $missing += $f } }
  if ($missing -contains 'quote-log.md') {
    $missing = @($missing | Where-Object { $_ -ne 'quote-log.md' })
    $out += "MISSING: quote-log.md -- build it, never by hand: python3 `"$QUOTE_LOG_PY`" build `"$buyerDir`" --write"
  }
  if ($missing.Count -gt 0) {
    $out += ("MISSING: " + ($missing -join ', ') + " -- create from the ca-rfq-intake skill's references/buyer-context-template.md " +
             "(FLAGS.md: bbs-foundations, bbs-claude-md-forge/references/flags-template.md).")
  }
  $ql = Join-Path $buyerDir 'quote-log.md'
  $fl = Join-Path $buyerDir 'FLAGS.md'
  if (Test-Path -LiteralPath $ql -PathType Leaf) {
    $out += Get-PrecedentBlock $ql
    $rows = Get-LogRows (Split-Lines (Read-Text $ql))
    $stale = @(Get-Stale $rows)
    if ($stale.Count -gt 0) {
      $out += "OUTCOMES TO CLOSE -- $($stale.Count) quote-log rows older than $STALE_DAYS days have no final outcome ($($FINAL_OUTCOMES -join ' / ')):"
      $top = $stale
      if ($stale.Count -gt 10) { $top = @($stale[0..9]) }
      foreach ($r in $top) { $out += $r.Line }
      if ($stale.Count -gt 10) { $out += "(+$($stale.Count - 10) more)" }
      $out += ((Split-Lines (Read-Text (Join-Path (Join-Path $PSScriptRoot 'desk-context') 'outcome-closeout.md'))) -join "`n").Replace('{RFQ_RECORD}', $RFQ_RECORD_PY).Replace('{QUOTE_LOG}', $QUOTE_LOG_PY)
    }
  }
  if (Test-Path -LiteralPath $fl -PathType Leaf) { $out += Get-FlagsBlock $fl }

  if ($marker) {
    try {
      New-Item -ItemType Directory -Force -Path (Split-Path -Parent $marker) | Out-Null
      New-Item -ItemType File -Force -Path $marker | Out-Null
    } catch { }
  }
  return $out
}

function ConvertTo-JsonString([string]$s) {
  $sb = New-Object System.Text.StringBuilder
  [void]$sb.Append('"')
  foreach ($ch in $s.ToCharArray()) {
    $c = [int]$ch
    if ($c -eq 34) { [void]$sb.Append('\"') }
    elseif ($c -eq 92) { [void]$sb.Append('\\') }
    elseif ($c -eq 10) { [void]$sb.Append('\n') }
    elseif ($c -eq 13) { [void]$sb.Append('\r') }
    elseif ($c -eq 9) { [void]$sb.Append('\t') }
    elseif ($c -eq 8) { [void]$sb.Append('\b') }
    elseif ($c -eq 12) { [void]$sb.Append('\f') }
    elseif ($c -lt 32 -or $c -gt 126) { [void]$sb.Append(('\u{0:x4}' -f $c)) }
    else { [void]$sb.Append($ch) }
  }
  [void]$sb.Append('"')
  return $sb.ToString()
}

function Emit([string]$text) {
  $bytes = $utf8.GetBytes($text)
  $stdout = [Console]::OpenStandardOutput()
  $stdout.Write($bytes, 0, $bytes.Length)
  $stdout.Flush()
}

try {
  $reader = New-Object System.IO.StreamReader([Console]::OpenStandardInput(), $utf8)
  $raw = $reader.ReadToEnd().TrimStart([char]0xFEFF)
  if (-not [string]::IsNullOrWhiteSpace($raw)) {
    $h = $null
    try { $h = $raw | ConvertFrom-Json } catch { $h = $null }
    if ($null -ne $h -and $h -isnot [array] -and $h -isnot [string] -and $h -isnot [ValueType]) {
      # Loaded once. Only SessionStart below reports a registry error; Get-BbsDesks hands back the
      # built-in California desk on any problem, so every other event just works.
      $deskLoad = Get-BbsDesks
      $desks = @($deskLoad.Desks)
      if ($h.hook_event_name -eq 'PostToolUse') {
        # The matcher includes Read for desk memory; the buyer-desk reminder is about writes only.
        $out = @()
        if (-not (($h.tool_name -is [string]) -and $h.tool_name -ceq 'Read')) { $out = @(Get-FirstWrite $h $desks) }
        $tp = $null
        if ($null -ne $h.tool_input) { $tp = $h.tool_input.file_path }
        if (($tp -is [string]) -and ($null -ne (Find-BbsDeskRoot -Path $tp -Desks $desks))) {
          . (Join-Path $PSScriptRoot 'desk-memory.ps1')
          $out += @(Get-MemoryFirstTouch $h $desks)
        }
        if ($out.Count -gt 0) {
          $ctx = $out -join "`n"
          Emit ('{"hookSpecificOutput":{"hookEventName":"PostToolUse","additionalContext":' + (ConvertTo-JsonString $ctx) + '}}')
        }
      } else {
        $d = [string]$h.cwd
        if ($d -and (Test-Path -LiteralPath $d)) {
          $out = @(Get-SessionStart $d $desks)
          if ($null -ne $deskLoad.Error) { $out += (Get-RegistryErrorLine ([string]$deskLoad.Error)) }
          if ($out.Count -gt 0) { Emit (($out -join "`n") + "`n") }
        }
      }
    }
  }
} catch { }
exit 0
