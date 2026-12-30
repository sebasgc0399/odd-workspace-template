# Using odd-ws

[Español](uso.md) · **English**

> odd-ws speaks Spanish: its commands, its messages and the files it sets up are in Spanish. For answers in English, add `please answer in English` to your first odd-ws command in each session, as in `/odd-ws:bootstrap please answer in English`.

This guide is for everyday use. If you haven't installed it yet, start with the [quick start](../README.en.md#quick-start). The other documents linked here are in Spanish.

Everything here works with the `controles` profile, the one the setup suggests. Tickets and the agents that write or review belong to the `completo` profile: they are in [Tickets](tickets.md).

Commands are written as in Claude Code. In Codex, `/odd-ws:graduar` is typed `$odd-ws:graduar`; in gentle-shell, `/skill:graduar`. On Windows, if you only use Codex or Pi, type `python` where it says `python3`.

| Your question | Where the answer is |
|---|---|
| Why did it stop my agent? | [What to do when it blocks or warns](#what-to-do-when-it-blocks-or-warns) |
| How do I keep a mistake from happening again? | [Correct and graduate](#correct-and-graduate) |
| My rule only warns. How do I make it block? | [Make a rule block](#make-a-rule-block) |
| How do I turn it off? | [Turn off a rule, a hook or everything](#turn-off-a-rule-a-hook-or-everything) |
| Nothing happens. Is it working? | [If nothing runs](#if-nothing-runs) |
| How do I use it with another CLI? | [Codex](#use-it-from-codex) or [gentle-shell](#use-it-from-gentle-shell) |

## Where everything lives

Everything is in your rules folder, the one `/odd-ws:bootstrap` set up and that has `workspace.config.json` in it. In this guide it's called the **instance**, and in the messages, *instancia*: it's the same thing. Nothing is committed in your code repos, unless you put the instance inside one.

Nobody pushes the instance for you: put it in a private remote, or your rules will exist on a single disk.

| What | What it is | Where it is |
|---|---|---|
| Layer (*capa*) | The files that share rules, by extension and by repo. For example, `sql` | `layers`, in `workspace.config.json` |
| Check (*chequeo*) | A rule that runs on its own after every edit | `.claude/reglas/verificar_<capa>.py` |
| Non-negotiables (*no-negociables*) | The rules the agent receives before its first edit in the layer | `.claude/skills/capa-<capa>/SKILL.md` |
| Matrix (*matriz*) | The list of all your rules, with where each one came from | `.claude/reglas/matriz.csv` |
| Calibration (*calibración*) | The test of each check against your code, which decides whether it can block | `.claude/registro/calibracion.json` |
| Paths (*rutas*) | Where each repo is on your machine. It isn't committed | `workspace.local.json` |

## Day to day

### Correct and graduate

When you correct the agent on something you don't want it to repeat, type `/odd-ws:graduar` in that same session. The agent writes the rule, tests it against your code and shows you a dry run. This is the dry run if it wrote `fetch` and you asked it to use `cliente.pedir()`. The agent gives you a shorter version, and shows you all of it if you ask:

```text
Ensayo de TS-01: no se escribió nada.

El error, tal cual:
  src/servicios/pedidos.ts
    const respuesta = await fetch(`${URL_API}/pedidos/${id}`);

La regla: llama a la API con cliente.pedir(), no con fetch
Busca `\bfetch\(` en cada línea nueva, solo en src/servicios.
Atrapa el error. Corre en los .ts, .tsx, .mts, .cts, .js, .jsx, .mjs, .cjs, .vue y .svelte. Se probó en «panel»: en 16 archivos salta 3 veces.
Desde ahora bloquea lo nuevo; lo que ya estaba (3 lugares) no se frena:
  src/servicios/clientes.ts:5: const respuesta = await fetch(`${URL_API}/clientes?buscar=…`);
  src/servicios/pedidos.ts:7: const respuesta = await fetch(`${URL_API}/pedidos${filtro}`);
  src/servicios/pedidos.ts:17: const respuesta = await fetch(`${URL_API}/pedidos/${id}/despacho`, {
Si prefieres corregir lo que ya estaba, hazlo y repite el ensayo.
```

In English, it says:

- **What happened:** "Dry run of TS-01: nothing was written." Then comes the mistake, exactly as it was.
- **The rule:** "Call the API with `cliente.pedir()`, not with `fetch`." It looks for `\bfetch\(` in every new line, only in `src/servicios`.
- **The test:** "It catches the mistake." Then come the file types it runs on, and the result: tested on "panel", it fires 3 times in 16 files.
- **What it will do:** "From now on it blocks what's new; what was already there (3 places) isn't blocked." Then come the 3 places.
- **Your other option:** "If you'd rather fix what was already there, do it and repeat the dry run."

With your yes, the rule goes into a commit in your instance, without a push, and your code doesn't change. If anything fails, everything stays as it was. You can run it from the instance or from the code repo, and it works even if the mistake never reached a commit. Before you say yes, check that the mistake is the one you corrected, because the rule is tested against that text. Then look at what the rule will do:

- **It blocks what's new.** The same mistake in code that was already committed isn't blocked: your yes accepts it as old, and the dry run lists it for you. If there are more than 5 places, it shows 5 spread across the whole list: check whether any is in code that isn't yours, like `vendor/`, and ask to leave that folder out. If there are 10 places or more, it makes you choose: narrow the rule, if it flags code that is fine, or accept them ([The baseline](capas-y-reglas.md#la-línea-base)).
- **It only warns,** if there's still something to fix. The dry run says what, and you repeat it afterwards.
- **It asks before a `git add`.** This is for a file that shouldn't go into a repo, like a JSON file with credentials. It's called a [guard](hooks.md#tus-guards-de-lo-que-entra-a-un-repo).

**If no code can check the correction,** there is no dry run. The agent suggests a line for that repo's `CLAUDE.md`, or its `AGENTS.md` if it has no `CLAUDE.md`, and with your yes writes it there, without committing, so you can review it. If the line was already there and the agent didn't follow it, it becomes a rule the agent is reminded of before it writes in the layer. It doesn't block anything.

The agent doesn't graduate on its own, although it sometimes reminds you: you type `/odd-ws:graduar` when you want a correction to stay. If what you're correcting is about taste or a product decision, and not something that can be checked, your agent's memory is often enough.

So you don't start from scratch, [`/odd-ws:cerrar memorias`](tickets.md#graduar-las-memorias-del-proyecto) suggests the rules that are already in the project's memories, and [`/odd-ws:paquetes`](#odd-wspaquetes) brings in the ones from another repo.

### What to do when it blocks or warns

Almost always, nothing: the agent reads the message and deals with it. You have to step in in three cases:

- **`guard-comandos pregunta antes de correr el comando:`** ("guard-comandos asks before running the command"). The command needs your yes, for example because it puts a `.env` into a repo. Say yes only if it's what you asked for. In Codex it arrives as a block, because a hook can't ask there.
- **`odd-ws frenó el comando`** ("odd-ws stopped the command"). It didn't run, and there's no one-time permission. If you really want it, run it yourself in your terminal.
- **`odd-ws: 1 problema en …`** ("1 problem in …"), **about something that is fine.** The rule is wrong: [fix it](#turn-off-a-rule-a-hook-or-everything).

For any other message, look it up by how it starts in [The agent tells me something stopped it](hooks.md#el-agente-me-dice-que-algo-lo-frenó).

### Make a rule block

Calibrate it: a check blocks when it catches its mistake and doesn't fire on your code. `/odd-ws:graduar` already does that for you. If the rule later goes back to warning, for example because you edited the checks file by hand, the notice says so:

```text
odd-ws: 1 aviso en src/servicios/bodegas.ts. El cambio ya quedó escrito y no se frenó nada; el agente corrige lo que sea suyo.
- línea 11, «const respuesta = await fetch(…)»: llama a la API con cliente.pedir(), no con fetch (TS-01)
TS-01 debería frenar y hoy solo avisa: cambió su código y falta probarla otra vez.
Para que frene, corrige lo de arriba y después corre /odd-ws:doctor y acepta que la pruebe otra vez.
```

In English: "1 notice in `src/servicios/bodegas.ts`. The change has already been written and nothing was blocked; the agent fixes whatever is its own." Then, after the line and the rule: "TS-01 should block and today it only warns: its code changed and it has to be tested again. To make it block, fix the above, then run `/odd-ws:doctor` and agree to have it tested again."

1. First fix what it flagged. The test reads the code as it is on disk, and that mistake would count against the rule.
2. Run `/odd-ws:doctor` and accept the `linea-base` fix.
3. Commit `.claude/registro/` in the instance. Until you do, `/odd-ws:graduar` won't save another check.

The exact conditions are in [When a rule blocks](capas-y-reglas.md#cuándo-bloquea-una-regla), and how much your rules block, in [Measure whether it works](capas-y-reglas.md#medir-si-funciona).

### Turn off a rule, a hook or everything

Pick the smallest one that works for you:

- **A rule that blocks something correct.** Tell the agent and ask it to fix the rule with `/odd-ws:graduar`: it shows you the change and, with your yes, the rule is fixed and keeps blocking. If you no longer want the rule, ask the agent to retire it. And if you can't fix it now, open a [dispute](capas-y-reglas.md#las-disputas): until you close it, the rule only warns, even about real mistakes.
- **A hook,** which is a script the CLI runs on its own before or after each action the agent takes. Put its name in `workspace.config.json`: `"disabled_hooks": ["revisar_turno"]`. The names, and what each one lets through, are in [Turn off a hook](hooks.md#apagar-un-hook).
- **Everything.** Go to [Uninstall](#uninstall).

### If nothing runs

If nothing happens, or if the agent repeated a mistake that already has a rule, run `/odd-ws:doctor` in the folder you're working in.

- **You just installed it.** Installing doesn't create anything: you still have to run `/odd-ws:bootstrap` ([Quick start](../README.en.md#quick-start)).
- **The command doesn't exist.** The plugin isn't in that folder: in Claude Code it's also installed in each repo, and a worktree counts as another folder ([Installation rules](#installation-rules)). If the session was already open when you installed it, run `/reload-plugins`.
- **The doctor marks `config` as FALTA** (missing). With a broken config, your rules don't run. The row says what to fix in `workspace.config.json` or in `workspace.local.json`: you fix it and run the doctor again. If only one repo's folder is missing, they run in the others.
- **The doctor flags `capas-cobertura`.** The file may not belong to any layer: add its extension to one. Or you renamed, in your code, the folder a layer or a rule was looking at: the row says which one, and how to fix it.
- **You moved or renamed the instance folder.** [Tell odd-ws where it is now](mudanza.md#si-solo-moviste-la-carpeta).
- **The doctor flags `registro-repos`.** The hooks don't know which instance your repo belongs to. Run the command it gives you ([From a code repo](hooks.md#desde-un-repo-de-código)).
- **The doctor flags `linea-base`.** That rule only warns today: the row says why.
- **It says «esta máquina no ha aceptado»** ("this machine hasn't accepted") **the rules.** It's a safeguard: they are code from whoever wrote them, and they run with your permissions. If you trust that folder, accept them with the doctor. If you don't, do nothing.
- **You use Codex.** Trust the hooks from `/hooks`: without that they don't run.
- **Everything is in order.** The rule looks for another form of the mistake. Correct the agent on that case and run `/odd-ws:graduar`.

### What your rules don't stop

- **The edit is already written when the check blocks it.** The message asks the agent to fix it. At the end of the turn there's one more round and, if it's still wrong, the turn ends anyway.
- **They run in the agent's session.** They don't look at what you edit and commit without it. For your repo's CI there's another guide: [Checks in CI](ci.md).
- **They don't look at a file without a layer** or one that git ignores.
- **They don't stop an agent that works around them on purpose.** That's what your system's sandbox is for.

## Skills

| Command | When to use it | Who triggers it |
|---|---|---|
| `/odd-ws:bootstrap` | To create the instance or complete it | Only you |
| `/odd-ws:doctor` | When something doesn't run, on a new machine or after updating | You or the agent |
| `/odd-ws:graduar` | When you correct something you don't want to see again | Only you |
| `/odd-ws:paquetes` | To bring in, update or remove the rules from another repo | Only you |
| `/odd-ws:enlaces` | To check or open the links in a `.md` | You or the agent |
| `/odd-ws:conocimiento` | To find docs that are out of date or have broken links | Only you |
| [`/odd-ws:cerrar memorias`](tickets.md#graduar-las-memorias-del-proyecto) | To turn the project's memories into rules | Only you |
| [`/odd-ws:abrir`](tickets.md#abrir-un-ticket) | When you start a ticket | Only you |
| [`/odd-ws:revisar`](tickets.md#revisar-antes-del-commit) | Before committing a change from a ticket | You or the agent |
| [`/odd-ws:cerrar`](tickets.md#cerrar-un-ticket) | When you finish a ticket | Only you |

The last three belong to the `completo` profile. "Only you" means the agent doesn't trigger it on its own, although Codex doesn't respect that mark. All the ones in this guide show you what they are going to write and wait for your yes.

### `/odd-ws:bootstrap`

It creates the instance, or completes the one that already exists without overwriting any file. It tells you what it will watch, in which repos and what it does from today, and asks you a single question. You can correct it in your own words ("the CSS too", "not that repo"):

- **The repos.** It suggests the ones in your `.code-workspace`, or the ones next to the folder: those with a similar name and, if none is similar, all of them. It asks only if it doesn't find any or if there are more than four.
- **The folder.** It uses a separate one, next to your repos. At the root of a code repo it asks you first: there, its files go into that repo's history, including a `.claude/settings.json` that turns odd-ws on for whoever pulls it, and if it already uses husky, lefthook or pre-commit, [odd-ws's pre-commit still has to be called from there](hooks.md#si-ya-usas-husky-lefthook-o-pre-commit). In a subfolder of a repo, the instance is left without its own git, its pre-commit and the first commit.
- **The layers,** one for each language with at least 10% of a repo's code. `.vue` and `.svelte` files go with TypeScript or JavaScript. It names what it leaves unwatched, including YAML and Dockerfiles, and writes in `sin_capa` what the doctor would warn you about later.
- **The profile** is `controles`. If you want tickets, or agents that write and review, ask for it: it's `completo`. You can switch later, but not back.

Your yes covers the instance's first commit, without a push, and turning odd-ws on in each repo, with `claude plugin install … --scope local`, except in one that has it turned off in its settings. If it gets interrupted, the same command finishes what's left. At the end it runs the doctor and shows you only what's missing.

If a repo already has written rules (a `CLAUDE.md`, a `CONTRIBUTING`), they are fine there: the agent reads them and almost always follows them. It offers you a check only for the ones code can check and that can't be undone, like deleting data or publishing a key, or that the agent already broke. Run it again if you add a layer to `workspace.config.json`: it creates what's missing.

Other keys in that file you can change:

| Key | What it changes |
|---|---|
| `repos.<repo>.agent_readonly` | With `true`, the agent asks before any git command that isn't read-only in that repo, except `fetch` and `worktree add`, and before a `gh` that isn't read-only. |
| `ask_before_commit` | With `true`, the skills ask you for another yes before each commit in the instance. In `graduar`, the yes to the dry run already covers the commit. |
| `disabled_hooks` | The hooks that don't run. |
| `sin_capa` | The extensions left without a layer on purpose, like `[".png", ".xml"]`. The doctor stops warning you about them. |
| `porque_al_editar` | With `"apagado"`, the agent no longer asks you before touching a known deviation. The default is `"indice"`, which does ask. |

### `/odd-ws:doctor`

It tells you what's missing on your machine and in the instance, and how many things are in order. If you want to see them all, ask for the full output (`--todo`). A FALTA (missing) has to be fixed; an AVISO (notice) is up to you. If the row has `arreglo:` (fix), the agent applies it with your yes. If it only has `cómo:` (how), you have to do it yourself.

These notices ask for a decision:

- **`linea-base`:** there are rules that should block and today only warn. It says which ones, why and what to do with each. If its code changed, accept the fix, which tests it again, and commit `.claude/registro/`.
- **`capas-cobertura`:** there are versioned files that no rule looks at. Add their extension to a layer if they are code, or to `sin_capa` if they aren't. Security rules (`.rules`, `.rego`) never go in `sin_capa`: give them a layer of their own.
- **`hooks-fallas`:** a hook failed and let through what it had to check. Go to [If a hook fails](hooks.md#si-un-hook-falla).
- **`plugin-root`:** when you commit in the instance, you get «no se encuentra el plugin odd-ws» ("the odd-ws plugin can't be found"). Accept its fix, which records where it is on this machine.
- **`instancia-hooks`:** the instance's pre-commit doesn't run. If you already use husky, lefthook or pre-commit, the `cómo:` has the line that calls it from there.
- **`hooks-de-repos`:** a repo has its own hooks, like a formatter. They run only if you open the session in that repo, not in the instance.
- **`plantillas`:** the plugin changed a file the instance had copied. Go to [Updating](actualizar.md#después-de-actualizar-las-plantillas-de-la-instancia).

### `/odd-ws:conocimiento`

It checks your project's docs and lists the problems: broken links, docs the index doesn't mention, docs that are out of date (the ones with `verificado: AAAA-MM-DD`, a year-month-day date, in the frontmatter, the block between `---` at the top, once 90 days have passed) and `path:line` references that no longer exist. It only reads.

First, tell it where they are in `workspace.config.json`. The paths are inside the instance: it can't look at the docs in a code repo.

```json
"knowledge": {"docs": "docs", "index": "CLAUDE.md"}
```

### `/odd-ws:enlaces`

It lists the links in a `.md`, with the broken ones apart, and opens the one you choose. Give it the path, for example `/odd-ws:enlaces docs/guia.md`, or a ticket's id.

It marks with `(ruta de la máquina)` ("machine path") the ones that only work on your computer, like `C:\…` or `~/…`. In a remote session it doesn't open anything and leaves you the path.

### `/odd-ws:paquetes`

It brings in a layer's rules from another git repo, pinned to a tag. It asks you for the URL, the tag and the layer, and shows you the plan. Read the copied code before the commit, because it runs with your permissions, and calibrate it: until then, its rules only warn. The details, and how to publish one, are in [Rule packages](capas-y-reglas.md#paquetes-de-reglas).

## The `controles` profile

It comes with the hooks, the rules by layer and the doctor. How you work and who reviews is up to you. `/odd-ws:abrir`, `/odd-ws:revisar` and closing a ticket don't apply: they say so and stop.

It's set by `"profile": "controles"` in `workspace.config.json`. Without that key, the profile is `completo`.

**If you use gentle-ai,** it still does the review ([how they share the work](#alongside-gentle-ai-and-engram)).

### Switch to `completo`

Switch if you want [a folder per task, and agents that write and review](tickets.md). There's no command to go back: you'd have to delete by hand what the bootstrap creates for `completo` (the tickets folder, the agents, the skills).

1. Remove `"profile": "controles"` from `workspace.config.json` and commit that change.
2. Delete the `CLAUDE.md` at the root of the instance. If you edited it, save your changes first.
3. Run `/odd-ws:bootstrap`. It creates what's missing and doesn't touch your rules.

## Use it in another project

Each project can have its own rules folder. Create a new one and follow the [quick start](../README.en.md#quick-start), with one more command before `claude plugin install`:

```text
claude plugin marketplace update odd-ws
```

Without it, Claude Code installs the version your machine already had saved, which may be old.

**Did you install odd-ws before `0.77.0`?** On that machine it's called `odd-ws@odd-workspace-template`. Keep that name here too: the commands for one name don't update the projects installed with the other, and they still say everything is up to date. In step 1 of the quick start, instead of the `claude plugin` commands, run these:

```text
claude plugin marketplace update odd-workspace-template
claude plugin install odd-ws@odd-workspace-template --scope project
```

That way, all your projects update with [the same commands](actualizar.md#si-lo-instalaste-antes-de-la-0770).

## Use it from Codex

It's [experimental](../README.en.md#where-it-works). Codex uses the same instance and the same rules. Skills are called with `$` and their full name, like `$odd-ws:graduar`.

1. **Install the plugin in Codex:**

   ```text
   codex plugin marketplace add sebasgc0399/odd-ws --ref odd-ws--v0.77.0
   codex plugin add odd-ws@odd-ws
   ```

   With `--ref` it stays on that version. Without it, Codex updates `odd-ws` on its own when it opens, and its hooks stop running without you choosing that.
2. **Open `codex` in the rules folder and trust the hooks.** It can be the one you already have, or a new one next to your repo, like `mi-repo-ws`. Agree to trust the folder and the `odd-ws` hooks when it asks you, or from `/hooks`. Without that trust they don't run, and Codex asks for it again every time you update.
3. **Set up the instance:**
   - **If it's new,** run `$odd-ws:bootstrap` and tell it you use Codex.
   - **If it already exists,** put both CLIs in `workspace.config.json`, `"hosts": ["claude-code", "codex"]`. Then run `$odd-ws:doctor` and accept the `codex-config` fix. In `completo`, also `codex-agentes`. When it's done, close Codex and open it again.
4. **If you had a session open in your repo, close it and resume it.** Until then it doesn't get the skills or the checks.

Two things change. What Claude Code asks you about, Codex blocks, and you run it yourself. And if Python doesn't start, everything goes through unchecked. The rest is in [What each CLI doesn't allow](hooks.md#lo-que-cada-cli-no-permite). The writers need more configuration: [Writers in Codex](tickets.md#writers-en-codex).

## Use it from gentle-shell

gentle-shell is Pi with subagents. It's [experimental](../README.en.md#where-it-works). It uses the same instance and the same rules, and skills are called with `/skill:`, like `/skill:graduar`.

1. **Install gentle-shell and the `odd-ws` package.** You need `npm` on the PATH.

   ```text
   npm i -g gentle-pi
   gentle-shell install git:github.com/sebasgc0399/odd-ws@odd-ws--v0.77.0
   ```

   If you open gentle-shell with `--link`, install with `gentle-shell --link install …`.
2. **Set up the instance.** Open gentle-shell in the rules folder, the one you already have or a new one next to your repo, like `mi-repo-ws`:
   - **If it's new,** run `/skill:bootstrap` and tell it you use Pi.
   - **If it already exists,** put Pi in `workspace.config.json`: `"hosts": ["claude-code", "pi"]`.
3. **Run `/skill:doctor`.** If it flags `pi-confianza`, run `/trust`: without that trust the instance's skills don't arrive. In `completo`, accept the `pi-agentes` fix.
4. **If you had a session open in your repo, close it and resume it.** Until then it doesn't get the skills or the checks.

The guards cover its shell tools: `bash`, `bash_background`, `monitor` and `powershell`.

**If the doctor doesn't start,** run it by hand from the root of the instance: `python3 <paquete>/plugin/scripts/doctor.py`. `<paquete>` (the package) is `~/.gentle-shell/agent/git/github.com/sebasgc0399/odd-ws`. With `--link`, it starts with `~/.pi/agent`.

Before launching a writer, read [Writers in gentle-shell](tickets.md#writers-en-gentle-shell).

## Alongside gentle-ai and engram

If you don't use [gentle-ai](https://github.com/Gentleman-Programming/gentle-ai) or [engram](https://github.com/Gentleman-Programming/engram), skip this section. `odd-ws` doesn't replace either of them, and neither is required:

| Tool | What it takes care of |
|---|---|
| gentle-ai | How the agent works: the flow, the delegation and the review |
| engram | What the agent remembers between sessions |
| odd-ws | What each project requires: the rules and the checks |

- **With engram,** `/odd-ws:cerrar memorias` reads the project's memories and shows you which ones are worth turning into rules.
- **With gentle-ai and the `controles` profile,** gentle-ai still does the review. The doctor warns you if that review is off in one of your repos (`rdd-<repo>`), because nobody else reviews there.
- **With gentle-ai and the `completo` profile,** `odd-ws` reviews. The doctor suggests turning off gentle-ai's automatic review only in the instance's clone, with your yes (`--arreglar rdd`). In your code repos it leaves that review alone, and warns you if it's still on.

## What your machine needs

You need Python, Git and your CLI, in the versions listed in the [README](../README.en.md#installation). `/odd-ws:doctor` checks each one.

**On Windows, check `python3`:** if a command in this guide opens the Store instead of running, see which Python to install in [If Python doesn't start](hooks.md#si-python-no-arranca).

The rest is optional:

| Tool | What for |
|---|---|
| PowerShell | The rules that analyze T-SQL. Without it they find nothing, and the doctor flags it if a calibrated rule needs it. |
| A git `credential.helper` | Pushing to GitHub without typing the password. |
| gentle-ai 4.2.0, engram 3.5.0 and jq | No hook needs them. If you use them, those are the minimum versions; if you don't, the doctor doesn't warn you. |

## Installation rules

In Claude Code, the plugin is installed per folder:

- **In the instance, with `--scope project`.** Without that option it's installed for your user, and the hooks run in all your projects.
- **In each code repo, with `--scope local`.** That way the hooks run in a session opened in the repo, and nothing is versioned in it. The bootstrap does it with your yes. To do it later, run this in the repo, and in each worktree where you open a session:

  ```text
  claude plugin install odd-ws@odd-ws --scope local
  ```

  In a session that was already open there, run `/reload-plugins` afterwards. If you installed odd-ws before `0.77.0`, use `odd-ws@odd-workspace-template`: [that's what yours is called](actualizar.md#si-lo-instalaste-antes-de-la-0770).

Also, each repo has to be in `~/.odd-ws/instancias.json`, which tells the hooks which instance it belongs to. The bootstrap writes it and, if it's missing, the doctor gives you the command in `registro-repos` ([From a code repo](hooks.md#desde-un-repo-de-código)).

You can also work from the instance: open the session there with `claude --add-dir <repo>`, or in VS Code put the instance folder first in the `.code-workspace`. Ticket sessions have their own rules: [Open a ticket's session](tickets.md#abrir-la-sesión-de-un-ticket).

## Uninstall

Your rules and your tickets are files in your instance: they stay. If you ask the agent how to remove odd-ws, `/odd-ws:doctor` does steps 1 and 2 with a single yes, and gives you the command for step 3.

**If you have another instance,** do only step 1 and Claude Code's `uninstall` in this one and its repos, and delete only this one's entries in `~/.odd-ws/instancias.json` and in `~/.odd-ws/aceptadas.json`. They share the rest.

If it's the only one, follow this order. In the commands, `<instancia>` is the path to your instance, and `<la fuente que instalaste>`, the source you installed:

1. **Unhook the instance's pre-commit:** `git -C <instancia> config --unset core.hooksPath .githooks`. Without the plugin, that hook blocks all its commits. If husky, lefthook or pre-commit calls it, remove that line too.
2. **Remove the plugin** and restart the open sessions:

   | CLI | Commands |
   |---|---|
   | Claude Code | `claude plugin uninstall odd-ws@odd-ws --scope project` in the instance, and with `--scope local` in each repo and worktree that has it. At the end, `claude plugin marketplace remove odd-ws` |
   | Codex | `codex plugin remove odd-ws@odd-ws` and `codex plugin marketplace remove odd-ws` |
   | gentle-shell (Pi) | `gentle-shell remove <la fuente que instalaste>`, with `--link` if you installed it that way |

   **If you installed it before `0.77.0`,** those commands take the old names: `odd-ws@odd-workspace-template` and, for the marketplace, `odd-workspace-template`. If you have both, remove both.

   In Claude Code, `claude plugin list --json` tells you which folders it's in (`projectPath`) and with which `scope`. If you remove the marketplace first, `odd-ws` stays in each repo's `enabledPlugins` and you delete it by hand.
3. **Delete what's left in your user folder yourself** (the guard stops the agent from doing it while its session is still open):

   ```bash
   rm -rf ~/.odd-ws/instancias.json ~/.odd-ws/instancias.json.candado ~/.odd-ws/aceptadas.json ~/.odd-ws/aceptadas.json.candado ~/.odd-ws/sin-python ~/.odd-ws/memorias ~/.claude/plugins/cache/odd-ws ~/.claude/plugins/cache/odd-workspace-template
   ```

   In PowerShell:

   ```powershell
   Remove-Item -Recurse -Force -ErrorAction Ignore ~/.odd-ws/instancias.json, ~/.odd-ws/instancias.json.candado, ~/.odd-ws/aceptadas.json, ~/.odd-ws/aceptadas.json.candado, ~/.odd-ws/sin-python, ~/.odd-ws/memorias, ~/.claude/plugins/cache/odd-ws, ~/.claude/plugins/cache/odd-workspace-template
   ```

   With Codex, also delete the `[hooks.state."odd-ws@…"]` tables from `~/.codex/config.toml`.

**If your instance is inside your code repo,** these stay there: `.claude/`, `.githooks/`, `workspace.config.json`, `workspace.local.json`, a few lines in `.gitattributes` and `.gitignore`, and its `CLAUDE.md`. Delete what you don't want, and check first whether `.claude/` has anything of yours.

**Check before you delete** `~/.odd-ws/denylist.txt`, which you wrote, or a repo's `.claude/settings.local.json`, which may have other keys of yours.

**Afterwards,** no guard or check runs on its own. Your rules' tests run by hand (`python3 .claude/reglas/verificar_<capa>.tests.py`), except the ones that import `odd_ws`. In a team instance, if only you are leaving, don't commit the change to its `.claude/settings.json`.

The details of each piece are in [`Doc/diseno.md`](diseno.md): [Bootstrap](diseno.md#bootstrap-bootstrappy-t8), [the doctor](diseno.md#6-fuera-del-plugin), [graduating](diseno.md#graduar-sin-ticket-graduar), [the `controles` profile](diseno.md#el-perfil-controles-profile-i62), [Codex](diseno.md#empaquetado-para-codex-codex-pluginpluginjson-y-hookshookscodexjson-f1c) and [Pi](diseno.md#shim-de-pi-pluginshim-hookshookspijson-f2b).
