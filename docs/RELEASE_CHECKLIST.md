# Release gates

## After Day 6 · laptop checklist

No manual PowerShell is required for the normal path.

- [ ] Download the reviewed ZIP or clone the explicit candidate branch. Check the checksum and extract into a writable folder. Back up an existing installation.
- [ ] Double-click **Setup.bat**. Confirm prerequisites and the existing model. Approve only the optional BGE cache download if needed. Run Setup twice to check idempotence and preserved settings.
- [ ] Double-click **Start.bat**. Confirm the workspace opens on 127.0.0.1:3000. A second Start should refuse to create a duplicate.
- [ ] Check Settings for Ollama, qwen2.5:3b, BGE and offline mode. Open **Test.bat**, choose 2 to check connectivity.
- [ ] Upload a non-sensitive text PDF with a known fact and page. Disconnect internet after setup. In New Research choose only that PDF and ask one offline question.
- [ ] Inspect the report, limitations, claim verdict and original citation page. Save Markdown and print a PDF. Check cancellation separately.
- [ ] Use **Stop.bat**. Confirm Ollama and unrelated programs remain available. Restart, check the saved run and stop again.
- [ ] Open **Test.bat** for each of 1, 3 and 4. Record actual Python and CPU encoder checks, text, JSON and temporary offline report outcomes.
- [ ] Run option 8 for the real three-case smoke. Save all three files from `ml/evaluation/results/local`. Check case errors and skips. Option 9 is a separate, potentially long full experiment.
- [ ] Capture safe [screenshots](assets/README.md) with real provider labels. Record the tested SHA, driver, runtime and model details. Keep private data out of Git.
- [ ] Fix any critical issues and repeat affected checks. Update [evaluation](EVALUATION.md#three-separate-records), progress, README, release notes and changelog with verified observations. Rerun CI on the reviewed revision.
- [ ] Resolve asset provenance and licensing obligations. Obtain explicit approval for the project license, release content and each remote operation. Only then consider stable v1.0.0.

## Branch and release procedure for the maintainer

At inspection the remote default was `feature/day-02-rag-pipeline`. Day 2
7941112, Day 3 758cd85, Day 4 8feee3c and Day 5 a109ebc formed a linear
history from Day 1 dcfb00c, including the local-first amendment 60676cc.
There was no main. Recheck before acting. Never force, rebase shared history
or delete a development branch.

Review the staged changes first. Use these commands only with explicit
approval for the corresponding operation. Do not commit private results.

```powershell
git status --short --branch
git ls-remote --symref origin HEAD "refs/heads/*" "refs/tags/*"
git diff --cached --check
git diff --cached --stat
git commit -m "chore(release): prepare ResearchHive AI release candidate and automated local deployment"
git push --set-upstream origin HEAD:refs/heads/feature/day-06-release-preparation
gh run list --repo Premrathour/ResearchHive-AI --branch feature/day-06-release-preparation
```

Build a private source ZIP from a clean, reviewed commit. Git archive
applies export-ignore to the unused legacy image. Check for secrets,
artifacts, models and private data again. Verify extraction on Windows.

```powershell
git archive --format=zip --prefix=ResearchHive-AI/ -o ../ResearchHive-AI-v1.0.0-rc.1.zip HEAD
Get-FileHash ../ResearchHive-AI-v1.0.0-rc.1.zip -Algorithm SHA256
```

For an **approved remote draft only**, after reviewing rights and the
candidate SHA, use GitHub Releases → Draft a new release. Choose the reviewed
Day 6 commit, proposed tag v1.0.0-rc.1, mark prerelease, paste
[the candidate notes](RELEASE_NOTES.md), attach the checked ZIP and checksum,
then save as draft. Do not publish without separate approval.

If main remains absent, create it only from the approved, validated revision
with a separate approval for the new branch. Confirm the SHA against the
tested revision before executing.

```powershell
git rev-parse HEAD
git push origin HEAD:refs/heads/main
```

If main exists, inspect divergence first. With approval, open a PR for
review and leave merge to the owner. Avoid pushing directly to existing main.

```powershell
git fetch origin refs/heads/main:refs/remotes/origin/main
git log --oneline --left-right origin/main...HEAD
gh pr create --base main --head feature/day-06-release-preparation --title "Prepare ResearchHive AI release candidate" --body-file docs/PULL_REQUEST.md
```

After main is reviewed and green, separately approve any change to the
default branch under GitHub Settings → General → Default branch. For stable
publication, repeat the local gates on the final revision, update the
candidate notes to the actual stable status, build a fresh v1.0.0 ZIP and
checksum, and obtain explicit final approval for the tag and publication.
In GitHub Releases choose the tested main SHA, create tag v1.0.0, attach
the reviewed files and publish only after checking the target SHA again.
No step here grants permission.
