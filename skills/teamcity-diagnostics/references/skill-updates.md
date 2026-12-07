# Keeping the CLI and This Skill Current

This skill changes often: new checks, corrected commands, gotchas found in real investigations.
Check once at the start of every diagnostics session, before the first request to the server, and
tell the user what you found. Never update anything yourself — the update is the user's.

## The TeamCity CLI

Whichever way the skill was installed, run `teamcity --version` first; it prints
`teamcity version <x.y.z>`. The skill needs **1.9.1 or later**: older releases lack commands and
options it uses, `teamcity update --check` among them. If the version is older, stop and ask the
user to update the CLI, and wait until they confirm:

| Installed with | Update command |
|---|---|
| Homebrew | `brew upgrade jetbrains/utils/teamcity` |
| the install script | `curl -fsSL https://jb.gg/tc/install \| bash` again |
| winget | `winget upgrade JetBrains.TeamCityCLI` |
| anything else | see the [TeamCity CLI documentation](https://jb.gg/tc/docs) |

If the user cannot update, go on with the installed CLI, and say in your findings that commands it
does not know were skipped.

## The skill

- **Installed through the TeamCity CLI** (the skill file is a short stub that runs
  `teamcity skill guide teamcity-diagnostics`): the guide comes from the `teamcity` binary, so the
  skill is as new as the CLI. With CLI 1.9.1 or later, run `teamcity update --check`; it only
  reports and never installs. If a newer release exists, suggest that the user runs
  `teamcity update` and then `teamcity skill update teamcity-diagnostics`.
- **Installed as the Claude Code plugin or copied by hand** (the full skill is on disk): compare the
  `version:` at the top of [SKILL.md](../SKILL.md) with the latest one in the repository:

  ```bash
  curl -fsSL https://raw.githubusercontent.com/JetBrains/teamcity-skills/main/skills/teamcity-diagnostics/SKILL.md \
    | sed -n 's/^version: *//p' | head -1
  ```

  If it is newer, suggest that the user updates the `teamcity` plugin from the `/plugin` menu, or
  copies `skills/teamcity-diagnostics` again from <https://github.com/JetBrains/teamcity-skills>.

If the check fails (no network, the command is missing) or the user prefers to go on, continue with
the installed version. Either way, state the skill version you worked with in your findings.
