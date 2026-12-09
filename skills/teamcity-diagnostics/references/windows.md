# Running on Windows

Read this before the first command when the shell is Git Bash, MSYS2 or PowerShell. The commands in
this skill are written for a POSIX shell; everything else about connecting is in
[Connecting through the TeamCity CLI](connecting.md).

The commands in this skill are written for a POSIX shell: bash, zsh, Git Bash or WSL.

**Use a POSIX shell when there is one.** Git for Windows installs Git Bash, and some agents run
their commands through it already. Check with `bash --version`. Git Bash's tools also work from
PowerShell by their full path, such as `& 'C:\Program Files\Git\usr\bin\grep.exe'`.

**In Git Bash, turn off path conversion.** Before it starts a Windows program such as `teamcity`,
Git Bash rewrites every argument that starts with `/` and looks like a file path into a Windows
path. `teamcity api '/app/rest/debug/threadDump'` then requests
`/C:/Program Files/Git/app/rest/debug/threadDump`, and the server answers `404` with its HTML
*Not found* page, exactly as if the endpoint did not exist in this version. Paths with a query
string, such as `/app/rest/server?fields=version`, are left alone, so only some calls fail: those
without one, such as `/app/metrics`, `/app/rest/debug/threadDump` or `/app/rest/swagger.json`.
Add `MSYS_NO_PATHCONV=1` to every call, next to the other variables:

```bash
MSYS_NO_PATHCONV=1 TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/debug/threadDump' --raw
```

- With it, every command in this skill works as written.
- `MSYS2_ARG_CONV_EXCL='*'` does the same in a plain MSYS2 shell.
- When an endpoint answers `404` with an HTML page, rerun the call with `--verbose`: it prints the
  URL the CLI requested. A path that starts with `/C:/` means the shell changed it, not that the
  server lacks the endpoint.
- WSL and the shells on Linux and macOS do not rewrite arguments.

**In PowerShell** (Windows PowerShell 5.1 or PowerShell 7), three things change.

1. **Set the variables as statements.** `TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api ...`
   is a syntax error in PowerShell. Set them first, in the same command:

   ```powershell
   $env:TEAMCITY_RO = '1'; $env:TEAMCITY_URL = '<server-url>'; teamcity api '/app/rest/server'
   ```

   The same applies to `YOUTRACK_RO=1` and to the node cookie,
   `$env:TEAMCITY_HEADER_COOKIE = 'X-TeamCity-Node-Id-Cookie=<node-id>'`.
   - A variable set this way stays set for the rest of the PowerShell session. That is what you
     want for `TEAMCITY_RO`. It is a risk for `TEAMCITY_URL` and the node cookie, because a later
     call can quietly go to the wrong server or node. Set all three at the start of every command,
     and clear the cookie when you are done with that node:
     `Remove-Item Env:TEAMCITY_HEADER_COOKIE`.
   - Some agents start a new shell for every command, and nothing carries over between them. The
     same habit covers that case.

2. **Never save output to a file with `>`, `Out-File` or `Set-Content` in PowerShell.** Windows
   PowerShell 5.1 re-encodes the output of a program before writing it. A zip saved with `teamcity api '...' --raw > logs.zip`
   is corrupted and does not open, and JSON or text is written as UTF-16, which other tools may
   not read. Let `cmd` do the redirection, and put the path in double quotes, because `&` in a
   query string separates commands in `cmd`:

   ```powershell
   $env:TEAMCITY_RO = '1'; $env:TEAMCITY_URL = '<server-url>'
   cmd /c "teamcity api `"/app/rest/server/files/logs/archived?name=teamcity_server_logs_main_%25timestamp%25.zip&locator=modified:-1d,size:100mb,pattern:(teamcity-server.log*,teamcity-diagnostics.log*)`" --raw > teamcity_server_logs_main.zip"
   ```

   - The backtick-quotes (`` `" ``) put double quotes inside the PowerShell string.
   - `%25timestamp%25` passes through `cmd` unchanged.
   - `Start-Process teamcity -ArgumentList 'api', '"<path>"', '--raw' -RedirectStandardOutput <file> -NoNewWindow -Wait`
     is just as safe.
   - Use this form for every response written to a file, not only zips.
   - Then check that a zip opens: `tar -tf <file>.zip`.

3. **Use the PowerShell equivalents of the tools.** Commands split over lines with `\` go on one
   line, or continue with a backtick. `curl` is an alias for `Invoke-WebRequest` in Windows
   PowerShell 5.1: always type `curl.exe`. `curl.exe` and `tar` come with Windows 10 and later.

   | In this skill | In PowerShell |
   |---|---|
   | `grep -E '<regex>' <files>` | `Select-String -Path <files> -Pattern '<regex>' -CaseSensitive`. Without `-CaseSensitive` it ignores case, unlike `grep`. |
   | `grep -h -o '<regex>'` | `Select-String ... -AllMatches \| ForEach-Object { $_.Matches.Value }` |
   | `grep -c` | `(Select-String ...).Count` |
   | `... \| sort \| uniq -c \| sort -rn` | `... \| Group-Object -NoElement \| Sort-Object Count -Descending` |
   | `head -n <n>`, `tail -n <n>` | `Select-Object -First <n>`, `Get-Content <file> -Tail <n>` |
   | `find . -name '<pattern>'` | `Get-ChildItem -Recurse -Filter '<pattern>'` |
   | `unzip -q <file>.zip -d <dir>` | `tar -xf <file>.zip -C <dir>` (create `<dir>` first), or `Expand-Archive <file>.zip <dir>` |
   | `mkdir -p <dir>` | `New-Item -ItemType Directory -Force <dir>` |
   | `sleep 60` | `Start-Sleep -Seconds 60` |
   | `python3` | `py -3`, or `python` |
   | packing a folder: `python3 -m zipfile -c <file>.zip <dir>` | `tar -a -cf <file>.zip <dir>`. `Compress-Archive` in 5.1 is slow and limited to 2 GB. |
   | `split -b 1000m <file> <file>.part-` | The loop below. `copy /b <file>.part-000+<file>.part-001 <file>` in `cmd` joins the parts again. |

   ```powershell
   $file = (Resolve-Path 'teamcity-diagnostics.zip').Path; $buf = New-Object byte[] 1000MB; $i = 0
   $in = [IO.File]::OpenRead($file)
   while (($n = $in.Read($buf, 0, $buf.Length)) -gt 0) { $out = [IO.File]::Create(('{0}.part-{1:d3}' -f $file, $i++)); $out.Write($buf, 0, $n); $out.Close() }
   $in.Close()
   ```

   `Select-String` is much slower than `grep` on large logs. Download the logs once, unpack them,
   and search the local copy, as everywhere in this skill. If Git Bash is installed, call its
   `grep` for files of hundreds of megabytes.

