# Security

Check these on every server you diagnose, and report what you find even when the problem you were
asked about is something else. They take a few requests, and a gap here matters more than most
performance problems. Every fix is the user's to make: recommend, do not change anything.

## Version and security fixes

Older TeamCity versions have known, published vulnerabilities, some of them exploited in the wild.
Check whether the server's version has security issues fixed in a later release.

- Take the `version` and `buildNumber` from `/app/rest/server` (see
  [First checks](connecting.md#first-checks)).
- JetBrains lists every fixed security issue, with its severity and the version that fixed it, at
  <https://www.jetbrains.com/privacy-security/issues-fixed/?product=TeamCity>. The page builds its
  table in the browser, so a plain download shows no data: open it in a browser if you have one,
  otherwise give the user the link and ask which issues are fixed in versions newer than theirs.
- The newer releases themselves are listed in <https://www.jetbrains.com/teamcity/update.xml>; how
  to read it, and how to find the fixes of the newer releases in the tracker, is in
  [Fixes released after the server's version](known-issues.md#fixes-released-after-the-servers-version).
- The server checks for new versions itself, when it can reach the internet, and logs
  `New TeamCity version is available: <version> (build <n>)` in `teamcity-server.log`.

When security issues are fixed in a newer release, recommend upgrading — to the latest bug-fix
release of the server's own line when that contains the fixes, which keeps the data format (see
[Going back](upgrades.md#going-back)), or to a newer line. Read the
[upgrade notes](upgrades.md#what-changed-between-the-two-versions) before recommending a jump of
several versions.

## Security patches

JetBrains fixes critical vulnerabilities in older versions with security patches: plugins listed
in the `security-updates` channel of the same
[`update.xml`](known-issues.md#fixes-released-after-the-servers-version). Check them in every diagnostics session,
whatever the problem, right after the version: a missing patch is worth a warning on its own.

```bash
grep -E '<name>|<version>|<description>|<requirements |<distribution ' teamcity-update.xml
```

Each patch is a `<plugin>` with a `<name>` (such as `fix_CVE_2026_63077`), a `<version>`, a
`<description>` of the vulnerability, `<requirements min-build="..." max-build="..."/>` and a
`<distribution url="..."/>` to download it from.

1. **Is it for this server?** It is when `min-build` ≤ the server's `buildNumber` ≤ `max-build`,
   both ends included; a missing bound does not limit that side. The same patch can be listed
   several times with different ranges, one per release line: it is for this server if any range
   holds. A server above the range does not need the patch: its release already contains the fix.
2. **Is it installed?** Patches are installed as plugins. List the plugins of every node (each
   loads its plugins separately, see [Third-Party Plugins](plugins.md#third-party-plugins)):

   ```bash
   TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/server/plugins?fields=plugin(name,displayName,version,loaded,disabled)' \
     -H 'Cookie: X-TeamCity-Node-Id-Cookie=<node-id>'
   ```

   The patch is installed when a plugin has exactly the patch's `name` and the same or a higher
   `version`.
3. **Warn when a patch is for this server but**
   - no plugin has its name, on any node or on some of them;
   - the installed version is lower than the patch's `<version>` — an older patch, superseded;
   - the plugin is there but `disabled`, or `loaded` is `false` (see the startup log for why).

   Put the warning at the top of your findings, separate from the problem being diagnosed: the
   patch name and version, the vulnerability from its `<description>`, and the nodes it is missing
   on. The two ways to close it are installing the patch (its download link is the `url` of its
   `<distribution>`) or upgrading to a release above the range — the latest bug-fix release from
   `update.xml`. Installing or upgrading is the user's decision; never do either yourself.

Without *View server settings* or *Edit project anywhere* the plugin list is not available: say that the patch
status could not be checked, and which patches apply to the server's build.

## Custom encryption key

TeamCity keeps secure values — passwords, tokens, keys in VCS roots, connections and parameters —
in its configuration files and database. Without a custom encryption key they are only
**scrambled** with a key built into the product: anyone who gets a copy of the files, a backup, a
support archive or a leaked settings repository can turn them back into plain text with no extra
knowledge. With a custom encryption key they are encrypted (AES), and reading them also needs the
key.

Where the key lives decides what it protects. Set in the server settings, it is stored in
`<data directory>/config/encryption-config.xml`: copies of the configuration without that file —
exported settings, a versioned settings repository, a support archive, copied project files — are
protected, but a full copy of the data directory carries the key along. Provided through the
`TEAMCITY_ENCRYPTION_KEYS` environment variable, the key is not on disk at all.

### The check

```bash
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/server/globalSettings?fields=useEncryption'
```

- `"useEncryption": true` — a custom key is in use.
- `"useEncryption": false` — secure values are only scrambled.
- It needs *View server settings*. Ask only for `useEncryption`; never request or print any other
  encryption field, and never download `config/encryption-config.xml`: it holds the key.
- A startup log line `Custom encryption keys are provided via TEAMCITY_ENCRYPTION_KEYS environment
  variable.` means the key comes from that environment variable rather than from the server's own
  settings.

### When it is off

Recommend enabling it, and explain why in the terms above. The setting is *Use custom encryption key*
on the server's *Global Settings* administration page; the key can also be provided through the
`TEAMCITY_ENCRYPTION_KEYS` environment variable. Point the user to *Encryption settings* in the
[documentation of the version](documentation.md#teamcity-documentation) for the steps, and tell
them what to plan for:

- By default the key is kept in the data directory, so it goes along with the data directory and
  its backups, and nothing more needs to be planned for it.
- For the strongest protection, provide the key through `TEAMCITY_ENCRYPTION_KEYS`, so it is not in
  the data directory or its backups. Then the key lives only in that variable: keep a copy of it
  somewhere safe, because without it the encrypted values cannot be read, and set it to the same key
  on every node of a multi-node setup and on every restored server.
- After enabling it, the server re-encrypts the existing values; follow the related health items
  until they are gone.

Enabling it changes the server: recommend it, do not do it. Servers set up on recent versions
usually have a key generated on their first start; servers upgraded from older versions often still
have it off.
