# Engineering skills

**1,264 skills covering every use case of software development.**

## Install using your AI

Copy this into your AI coding tool:

```text
Install the engineering skills from https://github.com/pokhrel-sh/skill for me.

1. Clone https://github.com/pokhrel-sh/skill to ~/engineering-skills. If it is already
   there, run `git pull` in it instead.
2. Work out which AI coding tool you are running in, and find its global instructions file.
   For example: ~/.claude/CLAUDE.md, ~/.codex/AGENTS.md or ~/.gemini/GEMINI.md.
3. Add the block below to that file, with ~ replaced by my full home path. Keep everything
   already in the file, and do not add the block twice.

   ## Engineering skills
   Only when I say "use skills": run
   `grep -rliE "^description:.*(term1|term2)" ~/engineering-skills/skills --include=SKILL.md`
   with two to four specific words (the technology and the symptom). It prints file names only.
   Read the one SKILL.md whose name fits best and follow it. If none fits, say so and carry on.

4. Do not copy all the skills into my tool's own skills folder. That many would fill up
   your context.
5. Test it: find the skill for "deadlock detected in postgres" and tell me its name.
6. Tell me which file you changed, how to undo it, and whether I need to restart.
```

Then start a request with **"use skills"** when you want one:

> use skills. My Postgres keeps logging "deadlock detected".

Nothing is loaded until you ask, so the library does not use up your tokens.

## Install manually

1. Clone the repo:

   ```bash
   git clone https://github.com/pokhrel-sh/skill ~/engineering-skills
   ```

2. Copy the skill folders you want into your tool's skills folder, such as `~/.claude/skills` or `~/.agents/skills`:

   ```bash
   mkdir -p ~/.claude/skills
   cp -R ~/engineering-skills/skills/databases/diagnose-database-deadlocks ~/.claude/skills/
   ```

To update, run `git pull` in `~/engineering-skills`. To remove it, delete that folder, the block in your instructions file and any skills you copied.
