# TeamCity Documentation

Read the documentation of the version the server runs, not the latest one: settings, defaults,
supported databases and Java versions, and log messages change between versions.

- The versioned URL puts the **major version** after `/help/teamcity/`:
  `https://www.jetbrains.com/help/teamcity/<major>/<page>.html`, for example
  `https://www.jetbrains.com/help/teamcity/2025.07/teamcity-server-logs.html`.
- The major version is the first two parts of `version` from `/app/rest/server`, as written:
  `2025.07` for `2025.07.3`, `2025.11` for `2025.11.2`. Keep the leading zero.
- **Never put a bug-fix version in the URL.** `/help/teamcity/2025.11.2/...` does not exist and
  silently redirects to the latest documentation, and so does any version that has no
  documentation, such as an EAP build. Check the final URL after redirects: if it lost the version,
  you are reading the latest documentation — say so when you quote it.
- The unversioned URL, `https://www.jetbrains.com/help/teamcity/<page>.html`, is the latest
  version. Use it only when the question is about a newer version — for example what an upgrade
  would bring.
- When you quote the documentation to the user, give the versioned link.
- For a specific error or symptom, the documentation is one of three sources: the
  [tracker](known-issues.md#known-issues-in-the-teamcity-tracker) for known bugs and their fixes, and the
  [knowledge base](knowledge-base.md#the-teamcity-knowledge-base) for problems support has solved
  before.
