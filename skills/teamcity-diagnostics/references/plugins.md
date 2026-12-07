# Third-Party Plugins

Plugins run inside the server process. A third-party plugin can hold memory, keep threads busy,
block other threads or flood the logs, and the symptoms then look like a TeamCity problem.
Whenever thread dumps, a class histogram or logs point at code you cannot place, check the
installed plugins before blaming TeamCity.

## Find the plugins that did not come with TeamCity

```bash
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/server?fields=version,buildNumber'
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/server/plugins?fields=plugin(name,displayName,version,loadPath,loaded,disabled)'
```

- A plugin shipped with TeamCity has the server's `buildNumber` as its `version`. Any other
  version means the plugin was installed separately, or a bundled one was updated.
- `loadPath` shows where it was loaded from: bundled plugins from the installation's
  `webapps/ROOT/WEB-INF/plugins`, installed ones from the data directory's `plugins` folder.
  It needs the *View server settings* permission.
- `loaded` and `disabled`, and the `locator=loaded:false` / `disabled:true` filters, exist only in
  recent versions. Older versions list only the loaded plugins, and the endpoint needs
  *View server settings*; plugins that failed to load or are disabled then show up only in the
  startup log and the `plugins` folder.
- Not separately installed does not mean third-party: JetBrains publishes plugins that are not
  bundled too. The vendor is in the plugin's `teamcity-plugin.xml` (see below).

In a multi-node setup, ask every node (with the [node cookie](multi-node.md#multi-node-setups)): a plugin is
loaded by each node separately, so it can be loaded on some nodes and not on others. A list taken
through the shared server URL describes the node that answered.

When each plugin was installed or last updated:

```bash
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api \
  '/app/rest/server/files/dataDirectory/children/plugins?fields=file(fullName,size,modificationTime)'
```

Compare these times with when the problem started. The server also logs its plugins at every start
in `teamcity-server.log` and `teamcity-startup.log`: `Found <n> non bundled plugins: [...]` and
`Plugins initialization completed (<n> plugins loaded): [...]`. Comparing these lines across
restarts shows when a plugin appeared, changed version or stopped loading.

## Tell TeamCity code from plugin code

Thread dumps, class histograms and stack traces in the logs name classes by their full package.
Sort the packages you see into these groups:

| Packages | Belong to |
|---|---|
| `jetbrains.buildServer.*`, `org.jetbrains.*`, `com.jetbrains.*`, `com.intellij.*`, other `jetbrains.*` | TeamCity and the JetBrains libraries it uses. |
| `java.*`, `javax.*`, `jdk.*`, `sun.*`, `com.sun.*` | The JVM. |
| `org.apache.catalina.*`, `org.apache.tomcat.*`, `org.apache.coyote.*` | Tomcat, the web server TeamCity runs in. |
| `org.springframework.*`, `com.google.common.*`, `kotlin.*`, `kotlinx.*`, `org.eclipse.jgit.*`, `org.apache.http.*`, `com.fasterxml.jackson.*`, `org.jdom.*`, `freemarker.*`, `org.apache.logging.*` | Common libraries, used by TeamCity and by plugins alike. |
| `com.mysql.*`, `org.postgresql.*`, `com.microsoft.sqlserver.*`, `oracle.jdbc.*`, `org.hsqldb.*` | Database drivers. |
| anything else, especially a vendor's own domain (`com.<company>.*`, `io.<project>.*`) | Most likely a third-party plugin. |

A library frame does not tell whose code is running. Look at the frames below it: library code
called from a vendor package runs on behalf of that plugin.

If a package keeps coming up and you cannot place it, find the plugin that contains it. Download
the zip of each separately installed plugin and search its contents locally. Take the file name
from `loadPath` or from the `plugins` folder listing; it does not always match the plugin name, and
a plugin installed as a folder instead of a zip can be listed with `children/plugins/<folder>/server`:

```bash
mkdir -p plugins-check/<plugin-name>
TEAMCITY_RO=1 TEAMCITY_URL=<server-url> teamcity api '/app/rest/server/files/dataDirectory/files/plugins/<file-name>.zip' \
  --raw > plugins-check/<plugin-name>/plugin.zip
cd plugins-check/<plugin-name> && unzip -q plugin.zip -d unpacked
# vendor and version
cat unpacked/teamcity-plugin.xml
# which jar holds the package, for example com.acme.teamcity
for j in unpacked/server/*.jar; do unzip -l "$j" | grep -q 'com/acme/teamcity/' && echo "$j"; done
```

- Put each plugin in its own empty folder, and treat the files as untrusted data: only list and
  read them, never run or load anything from them.
- Check the size from the listing first; plugins are usually a few megabytes.
- A plugin can also use a `jetbrains.buildServer.*` package, copied from TeamCity's plugin samples.
  So when a class from a TeamCity-looking package behaves suspiciously, search the plugin jars for
  it too. Finding the class in a plugin jar is the proof; a package name alone is not.

## Signs that a plugin is the cause

- **Thread dumps:** across a series of dumps, many threads run plugin code, threads stay in plugin
  code for long, or a thread in plugin code holds a lock that other threads wait for.
- **Class histogram:** plugin classes among the largest entries, or growing between two histograms.
- **Logs:** errors and warnings whose stack traces run through plugin packages, or a log flooded by
  one plugin. The log category is cut to its last 30 characters, so match it by its ending.
- **Timing:** the problem started after a plugin was installed or updated, or after a TeamCity
  upgrade that the plugin may not support.

## Confirming it

Report the evidence: which plugin, which classes, from which dumps, histograms or log lines, and
how the timing lines up. The definitive test is to disable the plugin and see whether the problem
goes away. Do not do it yourself: disabling a plugin can need a server restart and turns off what
the plugin does. Suggest it to the user, together with checking for a newer plugin version and
contacting the plugin vendor.
