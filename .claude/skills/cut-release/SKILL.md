---
name: cut-release
description: Cut a Wilsonic MTS-ESP release from main. Use when Marcus says he is ready to release, tag or ship a version ("/cut-release 0.45.0", "I'm ready to release 0.45", "tag a new release"). Prepares one pull request with the version bump, release notes, manual updates and social posts, then tags, watches the installers build, refreshes the screenshots and hands Marcus the draft to test and publish.
---

# Cut a release

Marcus gives the signal with a version, for example `/cut-release 0.45.0`.
If he gives none, propose the next minor version after `VERSION.txt` and
carry on. A suffix such as `0.45.0-beta` makes a pre-release.

The design and its history are in `plans/release-pipeline.md`, and the
how-to is in `release/README.md`. Read `.claude/rules/writing-style.md`
before writing any prose here: notes, manual text and posts are all in
Marcus's first-person voice.

## What is automatic and what is his

Automatic once the tag is pushed: `release.yml` builds, signs and notarizes
the macOS package, builds the Windows installer, and creates a **draft**
release with both files and the notes from `release/notes/v<version>.md`.
Publishing the draft fires `website-deploy-hook.yml`, and wilsonic.co then
shows the new installers, because the website reads the newest published
release. The website renders `docs/manual` from `main`, so manual text and
screenshots reach the site when they merge. No website pull request is
needed for a normal release.

Marcus's own steps, never done for him unless he says so in the chat:
merging the pull request, installing and testing both installers, clicking
Publish on the draft, and posting to social media.

## Stage 1: preflight

1. `git fetch origin` and work from a fresh `chore/release-<version>`
   worktree off `origin/main` (`scripts/worktree.sh new chore release-<version>`).
2. Stop and report if any of these fail:
   - the newest `plugin` and `research` workflow runs on `main` are green
     (`gh run list --branch main`);
   - no release or tag `v<version>` exists (`gh release view`, `git ls-remote --tags`);
   - the version is higher than `VERSION.txt`;
   - no other open pull request touches `*.jucer` (`gh pr list`), because
     the bump edits both.
3. List what merged since the last published release:
   `gh pr list --state merged --search "merged:>=<date of last release>"`
   and `git log v<last>..origin/main --oneline`. Read the pull requests
   that changed `Source/`. This list is the raw material for stages 2 to 4.

## Stage 2: the release pull request

One `chore/release-<version>` pull request holds all of this:

1. **Version.** `scripts/set-version.sh <version>`, then
   `scripts/check-version.sh`. Never edit `version.h` or the `.jucer`
   version by hand.
2. **Release notes** in `release/notes/v<version>.md`. Follow
   `release/notes/v0.44.0.md` for the shape: an opening paragraph, the line
   `<!-- installers -->` where the workflow puts the table of files and
   checksums, a paragraph on each installer, then New, Changed, Fixed and
   Thanks, and the "Full list of changes" compare link. Write about what a
   musician can now do, credit contributors by name, and leave out research
   and chore pull requests that changed nothing in the plugin. If a new
   scale design was added, give its design index, as CLAUDE.md asks.
3. **Manual.** Feature pull requests are meant to bring their own manual
   text (CONTRIBUTING.md), and this step is the backstop. Take every item
   under New and Changed in the notes, search `docs/manual/` for it, and
   write the missing section in this pull request. A release does not go to
   stage 3 with a New item that the manual does not cover, unless Marcus
   says in the chat to ship without it. Add a chapter to
   `docs/manual/manifest.json` and `docs/manual/README.md` when one is new.
4. **Screenshot manifest.** For a new design or a view that changed, add or
   edit an entry in `docs/manual/screenshots.json`. The pictures themselves
   come in stage 4 from the release binary. Screens that are still captured
   by hand (the `.jpg` files) go on a list for Marcus.
5. **Social posts** in `release/social/v<version>.md`, shaped like
   `release/social/v0.44.0.md`: a short post, a thread with every post under
   280 characters counting a link as 23, a longer post, and the pictures to
   attach. These are drafts for Marcus to edit and post.
6. Run `release/github/test-draft-release.sh` and
   `scripts/test-version-scripts.sh`, open the pull request, and tell
   Marcus it is ready. The pull request touches `release/`, so CI runs the
   unsigned dry run of the whole pipeline, which takes about an hour.

Then wait for Marcus to merge it.

## Stage 3: tag

After the merge, check that `origin/main` has `VERSION.txt` equal to the
version, then:

```bash
git tag v<version> origin/main && git push origin v<version>
```

The signal that started this skill covers the tag push. The run takes about
three and a half hours. Do not poll it in a loop; check it when Marcus asks
or when a notification arrives, and report a failure with the failing job's
log. If only the `release` job failed, delete any draft it left and re-run
that one job.

## Stage 4: after the draft exists

1. Confirm the draft has `Wilsonic_Mac_v<version>.pkg` and
   `Wilsonic_Win64_v<version>-unsigned.exe` and the notes read correctly
   (`gh release view v<version>`).
2. Regenerate the screenshots from the release package. Ask Marcus to quit
   any running Wilsonic first, because MTS-ESP allows one master:

   ```bash
   scripts/screenshots-from-pkg.sh <version>
   ```

   Look at each picture that changed. Open a `chore/release-<version>-screenshots`
   pull request with the changed images. When it merges, the deploy hook
   rebuilds the website.
3. Give Marcus the test gate from `plans/release-pipeline.md`, one step per
   message: install both files over the previous version, standalone opens,
   `auval -v aumu Wlsn Mrcs` passes, the VST3 loads in Live, a tuning
   reaches a client synth, WilsonicController loads.

## Stage 5: publish and announce

Marcus clicks Publish on the draft, or says in the chat to publish it, in
which case run `gh release edit v<version> --draft=false`. Then:

1. Check that the `Website deploy hook` run for the release event is green.
2. Open https://www.wilsonic.co/downloads and confirm both buttons point at
   `releases/download/v<version>/`. The page can take a few minutes.
3. Hand Marcus `release/social/v<version>.md` with the final links.
4. Add a dated entry to the decision log in `plans/release-pipeline.md` only
   if something about the process was decided or changed during this release.

## If something goes wrong

- A failed installer test: Marcus deletes the draft and the tag, the fix
  merges, and the same version is tagged again.
- A published release is never rebuilt. A fix after publishing is a new
  patch version through this same skill.
