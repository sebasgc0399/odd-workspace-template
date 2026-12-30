# ![odd-ws: don't let your agent make the same mistake twice.](Doc/img/odd-ws-banner.en.png)

[![Tests](https://github.com/sebasgc0399/odd-ws/actions/workflows/pruebas.yml/badge.svg?branch=main)](https://github.com/sebasgc0399/odd-ws/actions/workflows/pruebas.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

[Español](README.md) · **English**

**Don't let your agent make the same mistake twice.** `odd-ws` is a plugin for Claude Code: you correct the agent, save the correction with a command, and it becomes a rule for your project. The agent reads it before it writes. If a program can also check the rule, that program reviews every edit and, when the mistake slips through, asks the agent to fix it.

> odd-ws speaks Spanish: its commands, its messages and the files it sets up are in Spanish. For answers in English, add `please answer in English` to your first odd-ws command in each session, as in `/odd-ws:bootstrap please answer in English`.

It also works with Codex CLI and gentle-shell (Pi), as an [experimental](#where-it-works) feature. It doesn't work with Cursor or Copilot.

**Current version:** `0.77.0` ([what changed](CHANGELOG.md))

[Quick start](#quick-start) · [Usage guide](Doc/uso.en.md) · [Project page](https://sebasgc0399.github.io/odd-ws/en/)

## What it looks like

In your project, API calls go through `cliente.pedir()`. The agent doesn't know that and writes `fetch`. You correct it once and save the correction:

<img src="Doc/img/de-la-correccion-a-la-regla.en.png" width="560" alt="From correction to rule, in four steps. One: the agent writes fetch, but your project uses cliente.pedir() for that. Two: you correct it in the chat. Three: you run /odd-ws:graduar, see the rule, say yes, and it stays in your rules folder as TS-01. Four: from then on, the agent reads it before writing; if it still writes fetch, a check flags the edit and the agent fixes it.">

Before saving it, `/odd-ws:graduar` shows you the rule and which other files already have that mistake. Without your yes, it writes nothing.

This is how the message in the last panel starts. It's what the agent gets if a `fetch` slips through:

```text
odd-ws: 1 problema en src/servicios/bodegas.ts. El cambio quedó escrito y el agente
lo corrige ahora; si necesita algo de ti, te lo pregunta.
- línea 11, «const respuesta = await fetch(…)»: llama a la API con cliente.pedir(),
  no con fetch (TS-01)
```

In English: "1 problem in `src/servicios/bodegas.ts`. The change has been written and the agent is fixing it now; if it needs anything from you, it will ask. Line 11: call the API with `cliente.pedir()`, not with `fetch` (TS-01)."

Claude Code shows it in red, as if something had failed. It's the rule doing its job.

## Do you need it, or is one line enough?

Try the free option first: write the correction in your `CLAUDE.md`. It's almost always enough. We measured it with eight conventions, in short sessions and in files that still had the old code:

| Where the correction was | Sessions that repeated the mistake |
|---|---|
| Only in an old chat, without auto memory | 16 of 16 |
| In one line of `CLAUDE.md` | 0 of 24 |
| In an `odd-ws` rule | 0 of 24 |

The line and the rule did equally well, and with the rule each task [took longer](#what-it-does-and-what-it-doesnt). What helped was that the agent read the correction before writing. In those sessions, the check had nothing to catch.

If the line asks for something else along with the change, like a note in `CHANGELOG.md`, and the agent skips it, add "this goes in the same change, even if nobody asks for it".

Sometimes you don't even need the line. If the correction already shows in the code nearby, the agent may copy it. And Claude Code's auto memory, which is on by default, sometimes saves it: 1 of 10 corrections in one measurement, and 9 of 10 in another. The details are in [line versus rule](odd/estudios/linea-contra-regla.md) and [real use](odd/estudios/uso-real.md).

**`odd-ws` is worth it when:**

- the agent gets it wrong again with the line already written;
- the mistake can't be undone, like a force push or a `.env` in a commit;
- you want a program to check it on every edit, instead of only having the agent read it.

**Don't expect a check for every correction.** In two weeks on a real project, only 2 of 20 corrections could become one; 11 fit in a line, and 7 were about taste or product decisions.

When no program can check it, `/odd-ws:graduar` suggests that line and, with your yes, writes it in the `CLAUDE.md` of your code repo, without committing. If the line was already there and the agent skipped it, the correction is saved as a rule, and the agent receives it just before its first edit in that part of the project. We also tested eight conventions that ask for extra work, and the line failed in one: there, the agent followed it in 1 of 3 sessions with the line and in 6 of 6 with the rule.

## Quick start

You'll have two folders: your repo, which stays as it is, and one next to it for your rules.

<img src="Doc/img/donde-vive-cada-cosa.en.png" width="560" alt="Where everything lives. At the top, mi-repo: your code, where you work as usual and odd-ws commits nothing. At the bottom, mi-repo-ws: your rules folder, separate and with its own git. With /odd-ws:graduar, the rule is saved in mi-repo-ws and used when you work in mi-repo.">

You need Python 3.10 or later, Git, and Claude Code 2.1.284 or later ([details](#installation)).

1. **Create the folder for your rules, next to your repo, and install the plugin there.** If your repo is called `mi-repo`, run this from the folder that contains it:

   ```text
   mkdir mi-repo-ws
   cd mi-repo-ws
   claude plugin marketplace add sebasgc0399/odd-ws
   claude plugin install odd-ws@odd-ws --scope project
   ```

   With `--scope project`, it's installed only in that folder, and step 3 turns it on in your repo. Without that option, it's on in all your projects.

2. **Open `claude` there.** The first thing it asks is whether you trust the folder. It's yours, so choose yes: the option selected by default is "No".

3. **Type `/odd-ws:bootstrap please answer in English`.** Without that last part, the setup runs in Spanish, even if you reply in English. The agent tells you what it will look after and in which repos. With your yes, it also turns odd-ws on in those repos, in a local file that git ignores (`.claude/settings.local.json`). Nothing is committed in your code.

4. **Go back to your repo and work as usual.** If you already had a session open there, type `/reload-plugins`. When you correct something you don't want to see again, type `/odd-ws:graduar`.

**Already using `odd-ws`?** Don't repeat these steps: to get a newer version, follow [Updating](Doc/actualizar.md). For another project, follow [these steps](Doc/uso.en.md#use-it-in-another-project).

**Just trying it out?** Ask the agent how to remove `odd-ws` and it takes you through it step by step ([Uninstall](Doc/uso.en.md#uninstall)). You keep your rules.

## What it does and what it doesn't

- **Your rules live in their own folder,** with its own git. The documentation calls it the *instance* (*instancia*). Nobody pushes it for you: put it in a private remote, or it will exist on a single disk.
- **It guards the agent's commands from day one, without any rules.** It blocks a force push, a `git reset --hard`, and deleting a folder that has work of yours in it. It asks you before a `.env` or a private key goes into a commit. It doesn't recognize a bare token or a password.
- **It isn't a sandbox.** It prevents slips and shortcuts, but it doesn't stop an agent that works around it on purpose. Keep your CLI's permissions on.
- **It doesn't send your code anywhere,** and the checks don't call a model: they are programs that run on your machine. What uses tokens is what the agent reads: your rules, the notices and the `odd-ws` commands.
- **It makes you wait a little.** With `0.74.0`, on Windows and with the machine idle, it's about 0.2 seconds per command and 0.6 per edit. In the sessions in the table, with `0.52.0` and the machine busy, each whole task took about 7 seconds longer.
- **It doesn't check your own edits,** except while the agent is working: at the end of its turn, it checks everything that changed, yours included.
- **It doesn't replace your linter.** If your linter already has the rule, turn it on there, because the linter understands the syntax. A check looks for a piece of text in the new lines, which is why it works in any language.

Do you work with tickets, or want agents that review before the commit? That's the `completo` profile: [Tickets](Doc/tickets.md). Do you use gentle-ai or engram? See [how they share the work](Doc/uso.en.md#alongside-gentle-ai-and-engram).

## Installation

With Claude Code, follow the [quick start](#quick-start). This is what your machine needs:

| Tool | Version |
|---|---|
| Python, callable as `python3` | 3.10 or later. The doctor needs 3.11 or later to read Codex's config |
| Git | On Windows, Git for Windows: its `sh` launches Claude Code's hooks |
| Claude Code | 2.1.284 or later; 2.1.295 or later recommended |
| Codex CLI, if you use it | 0.144 or later; 0.167 or later for the writers. On Windows, its hooks launch `python` |
| Pi, if you use it | 1.5.0 or later. On Windows, its hooks launch `python` |
| gentle-shell, for the writers in Pi | The one from `npm i -g gentle-pi`. Without it, Pi runs the guards but not the writers |

On Windows, `python3` comes from python.org's Python install manager and from the Microsoft Store, not from the classic installer. If anything is missing, `/odd-ws:doctor` tells you.

### With Codex CLI

The steps are in [Use it from Codex](Doc/uso.en.md#use-it-from-codex). There's one you can't skip: trusting the hooks in `/hooks`. Without that, they don't run.

### With gentle-shell (Pi)

The steps are in [Use it from gentle-shell](Doc/uso.en.md#use-it-from-gentle-shell). The rules folder is the same for all three CLIs.

## Where it works

| CLI | Windows | Linux and macOS |
|---|---|---|
| Claude Code | The author, on their own projects, and CI | CI |
| Codex CLI | Tested by hand, and CI | CI |
| gentle-shell (Pi) | Tested by hand, and CI | CI |

CI runs every test on Windows, Linux and macOS with each change. Every Monday it also installs `odd-ws` in the three actual CLIs, on Linux and macOS, where nobody uses it daily yet.

Codex, gentle-shell and the agents that write code are **experimental**: they get fixes, not new features.

`odd-ws` is made by one person, who uses it on their own projects. Nobody else has used it for a week straight yet. If you try it, [tell me how it went](https://github.com/sebasgc0399/odd-ws/issues).

## Documentation

The usage guide is in English. The other documents are in Spanish.

| | If you want to… | Read |
|---|---|---|
| **Getting started** | Use it every day, or remove it | [Usage guide](Doc/uso.en.md) |
| | Update it | [Updating](Doc/actualizar.md) |
| **Something stopped me** | Understand a message from `odd-ws` | [Messages and hooks](Doc/hooks.md) |
| | Find out why nothing happened | [If nothing runs](Doc/uso.en.md#if-nothing-runs) |
| **In depth** | Write or share rules | [Layers and rules](Doc/capas-y-reglas.md) · [As a team](Doc/equipo.md) · [In CI](Doc/ci.md) |
| | Work with tickets | [Tickets](Doc/tickets.md) |
| | Move your rules folder | [Moving](Doc/mudanza.md) |
| | Know what can leave your machine | [Security](SECURITY.md) |
| | Understand why it's like this, or change it | [The reasons](Doc/porque.md) · [Design](Doc/diseno.md) · [Contributing](CONTRIBUTING.md) |

## License

[MIT](LICENSE).
