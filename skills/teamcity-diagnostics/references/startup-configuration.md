# Server Configuration from the Startup Log

Every start writes the server's effective configuration to `teamcity-startup.log`. Download it as
described in [Possible Regressions After an Upgrade](upgrades.md#was-there-an-upgrade-and-when) and read the
block that follows each `Starting TeamCity server` line. Compare starts with each other: a setting
that appeared or changed just before the problem began is a lead.

## Internal properties

Internal properties change the server's behavior, often for troubleshooting or as a workaround, and
are easily forgotten afterwards. Each start lists the ones set on the server:

```
Server internal properties (3): teamcity.some.property=value; teamcity.other.property=true; ...
```

- The line is absent when no internal property is set.
- Values are not masked. Redact anything that looks like a password, token or key before quoting
  the line.
- Internal properties can also be set as `-D` options of the JVM. Those are in the
  `Java: ...; JVM parameters: ...` line of the same start, together with the memory settings such as
  `-Xmx`.
- The properties file itself is `config/internal.properties` of the data directory. It can change
  while the server runs and is reread without a restart, so the startup line shows the state at the
  last start only: read the file for the current state.
- For every property, say what it is for if the user knows, and ask whether it is still needed.
  Properties that were set for an old problem, copied from the internet, or that switch on debug
  behavior can themselves cause slowness. Search the [tracker](known-issues.md#known-issues-in-the-teamcity-tracker)
  for a property name to find why it is recommended.
- Never suggest adding, changing or removing a property yourself. Report which properties are set
  and what you know about them, and tell the user to review any change with the TeamCity team
  first.

## Database configuration

Each start logs how the server connects to the database:

- `Database connection URL: ...` — the database type and server. Redact credentials if the URL
  contains any.
- `Using internal (HSQL) database` — the built-in database, meant for evaluation only. On a server
  in real use it is a cause of slowness by itself: recommend migrating to an external database.
- `Effective database connection properties:` — the JDBC driver properties, each marked with where
  it comes from: `[JDBC URL]`, `[connectionProperties.*]` or `[defaults]`.
- `JDBC driver version: ...` and `Database system version: ...` — check both against the supported
  versions in the [documentation of this version](documentation.md#teamcity-documentation).
- `Database character set`, `Database collation` and similar lines, plus warnings such as
  `Unknown database property: ...` — a typo in `database.properties` is silently ignored apart from
  this warning.

**Check the connection pool size.** The `maxConnections` setting limits how many database
connections the server can use at once. It should be **50 or more**; with fewer, threads queue for a
connection under load, and the server slows down although the database is fine — the
[`DB connection acquired in <n>ms`](thread-dumps.md#reading-thread-dumps) values in thread dumps go up. The default
is 50.

The startup log does not show `maxConnections`. **Do not download `config/database.properties`**
to find it: the file holds the database password. It may not hold the setting at all either — the
server can take its connection settings from the `TEAMCITY_DB_URL`, `TEAMCITY_DB_USER` and
`TEAMCITY_DB_PASSWORD` environment variables (a start that does so logs
`The following database properties were read from the process environment: ...`), and those cannot
set the pool size. Find the pool size from what the server reports instead:

- `Database connections pool exhausted: all <n> connections are busy for <s> seconds.` in
  `teamcity-server.log`, and the same text at the top of thread dumps saved with the
  `dbPoolExhausted` reason: `<n>` is the pool size, and the message itself means the pool ran out.
- In a [thread dump series](thread-dumps.md#thread-dump-series), the number of threads with
  `DB connection acquired in` in their name is the number of connections in use at that moment. It
  never exceeds the pool size; if it keeps stopping at the same number while acquire times are
  high, that number is the pool size and the pool is too small for the load.
- The `database_connections_active` metric in `/app/metrics` shows the same, over time.

If none of these shows it, ask the user for the `maxConnections` value in the server's
`database.properties`, and say that it defaults to 50 when it is not set. Below 50, recommend
raising it to at least 50, checking that the database server allows enough connections for all
TeamCity nodes together, and restarting the server.
