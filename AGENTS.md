# R9 working agreements

Read [README.md](README.md) for verified behavior and [backlog.md](backlog.md) for open work. Use the matching [Android 10](kernel/android-10/README.md) or [Android 12](kernel/android-12/README.md) build guide for toolchain and input requirements.

## Before changing anything

- Check `git status --short --branch` and applicable nested instructions. Preserve unrelated work. Stop if changes overlap.
- For substantial, multi-file, permission, data or behavior changes, inspect first. Propose files, implementation, tests and risks. Wait for approval and revisit material changes.
- Ask before adding dependencies or using subagents. Pin approved dependencies. Stop after two failed fixes and report the evidence.
- Keep device work separate from offline work. Get explicit approval for each proposed flash, slot change or other persistent device modification. Never infer approval from a previous experiment.

## Firmware and app work

- Identify model, build, active slot and update state from the device before each test. Treat slot labels as mutable. Preserve a known-working stock fallback and a matching stock image. Document recovery limitations and stop on a mismatch.
- Pin patches to the exact stock image hash. Check the original instructions, table bounds, register use, timing, image layout and hashes. Rebuild from stock, compare the decompressed diff and require independent review before a hardware trial.
- Validate Android 10 and Android 12 separately. Never reuse offsets across builds. Distinguish static analysis, simulation and observed device results.
- Preserve factory behavior, independent lighting zones and last-writer-wins control. Avoid polling, repeated writes and changes to FiiO services unless testing establishes a need.

## RGB Lab

- See [app/README.md](app/README.md) for toolchain versions and required environment variables. Run `bash scripts/build-lab.sh --test` for host tests and strict Java compilation. The full build additionally checks alignment, signature and permissions. Keep LAB_KEYS private and outside Git.
- Android 14 offline integration: use `bash scripts/build-lab.sh --candidate` with a separately approved candidate signing directory. Verify the bundle, intended policy and serialized images using the commands in `docs/android-14-fiio-candidate.md`. A signed APK does not establish firmware trust or runtime enforcement.
- Keep UI writes off the main thread and test hardware access separately from simulated file writes. Installation is a separate device action.

## Repository hygiene and checks

- Keep firmware, proprietary APKs, device dumps, credentials, signing material and local artifacts out of Git. Use lowercase kebab-case for new names except conventional root files. Route scripts to `scripts/`, notes to `docs/` and local scratch data to `inbox/`. Do not stage scratch data.
- Run relevant tests, lint and type checks. Add coverage for changed behavior. For documentation, verify links, inspect the staged diff and run `git diff --cached --check`. Report failures and unavailable checks. For Android 12 run the build and test commands in its guide. For Android 10, from the root use `python3 -B kernel/android-10/build.py inbox/stock-boot.img inbox/rgb-test.img` with a fresh output path, then `python3 -B tests/test-rgb.py inbox/stock-boot.img inbox/rgb-test.img`.
- Update affected documentation and examples. Stage only intended paths, use Conventional Commits and push `main` without rewriting history unless instructed otherwise.
