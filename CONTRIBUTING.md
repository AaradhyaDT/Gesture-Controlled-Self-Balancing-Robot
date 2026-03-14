# Contributing Guidelines

Thank you for contributing to the **Gesture-Controlled Self-Balancing Robot (SBR)** project!

---

## Getting Started

1. **Accept your GitHub invitation** — check your email or visit:
   `https://github.com/AaradhyaDT/Gesture-Controlled-Self-Balancing-Robot/invitations`
2. Fork the repository and create your branch from `main`.
3. Set up your local environment (see Quickstart in `V7/README.md`).

---

## Branch Naming Convention

| Type | Format | Example |
|------|--------|---------|
| Feature | `feature/short-description` | `feature/add-wrist-gesture` |
| Bug fix | `fix/short-description` | `fix/config-camera-keys` |
| Firmware | `firmware/short-description` | `firmware/eeprom-calibration` |
| Documentation | `docs/short-description` | `docs/update-hardware-ref` |

> **Never push directly to `main`.** All changes must go through a Pull Request.

---

## Workflow

1. Create a branch from `main` using the naming convention above.
2. Make your changes — keep commits focused and atomic.
3. Use descriptive commit messages:
   - ✅ `fix: correct camera key nesting in config.json`
   - ✅ `feat: add wrist-angle gesture for speed control`
   - ❌ `fixed stuff`
   - ❌ `update`
4. Ensure all tests pass locally before opening a PR:
   ```
   python V7/tests/run_all_tests.py
   ```
5. Ensure linting passes:
   ```
   flake8 V7/ --max-line-length=120
   ```
6. Open a Pull Request using the PR template — fill in every section.
7. Address all review comments before requesting a re-review.

---

## Areas of the Codebase

| Area | Files | Notes |
|------|-------|-------|
| Python app | `V7/*.py` | MediaPipe, OpenCV, pyserial |
| Arduino firmware | `V7/SBR_7/SBR_7.ino` | Requires hardware test before merging |
| Configuration | `V7/config.json` | See `config.example.json` for structure |
| Tests | `V7/tests/` | Add or update tests for every change |
| Documentation | `*.md` | Keep hardware doc and README in sync |

---

## Pull Requests

- All PRs require **at least one approval** before merging.
- CI must pass (tests + lint) — this is enforced automatically.
- **Firmware changes** (`SBR_7.ino`) must include a note confirming hardware testing on the physical robot.
- Keep PRs small and focused — one logical change per PR.

---

## Testing

- Add or update tests in `V7/tests/` for every new feature or bug fix.
- Run the full suite before submitting:
  ```
  python V7/tests/run_all_tests.py
  ```
- For firmware changes, test on the physical robot and document results in the PR description.
- The closed-loop test (`test_main_closed_loop.py`) uses a mock serial interface — no robot required for Python-only changes.

---

## Configuration Changes

- **Never commit your personal `config.json`** — it is listed in `.gitignore`.
- If you add a new config field, update `V7/config.example.json` and document the field in `V7/README.md`.

---

## Code Review

- All PRs require at least one approval before merging.
- Address all review comments before requesting another review.
- Be respectful and constructive — review the code, not the person.

---

## Security

- Report vulnerabilities privately via the instructions in `SECURITY.md`.
- Do **not** open a public issue for security bugs.
- Do **not** commit real COM port paths, Bluetooth PINs, or credentials.

---

## Questions?

Open an issue or contact the maintainer (@AaradhyaDT).