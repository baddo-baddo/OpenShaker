# Contributing to OpenShaker

OpenShaker is maintained by one person and built with Gemini, an AI model made by Google. Feel reports, bug reports and pull requests are welcome.

## Tell us how it feels

OpenShaker was calibrated on one ButtKicker PRO rig. Reports from other shakers, amplifiers, mounts and games help expand hardware coverage:

- **[Hardware / feel report](https://github.com/baddo-baddo/OpenShaker/issues/new?template=hardware_feel_report.yml):** what works, and what feels too strong, too weak or missing.
- **[Bug report](https://github.com/baddo-baddo/OpenShaker/issues/new?template=bug_report.yml):** broken behavior or errors.
- **[Idea](https://github.com/baddo-baddo/OpenShaker/issues/new?template=feature_request.yml):** new games, effects or improvements.
- **[Discussions](https://github.com/baddo-baddo/OpenShaker/discussions):** setup questions and discussion.

Picking **Send feedback / report a bug** in the tray menu opens the same GitHub page without sending anything automatically. Check logs from `%APPDATA%\OpenShaker\logs` before attaching them, as file paths can contain your Windows user name.

## Working on the code

Run from source (Python 3.10+, tested with 3.13):

```powershell
py -3 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python openshaker\app.pyw
```

Run the test suite before opening a pull request:

```powershell
.venv\Scripts\python -m unittest discover -s tests
```

- **Tests fake the system.** Tests must never touch the real Windows registry, running processes, audio endpoints, network ports or user files. Use the fakes in `tests/fakes.py`.
- **Keep pull requests focused:** one fix or feature per PR, with a regression test when behavior changes.
- **Update docs** in `README.md` or `docs/wiki/` whenever user-visible behavior changes.
- Build the installer with `installer\build.bat` (64-bit Python 3.13 and Inno Setup 6). Architecture and calibration tools are documented in [docs/DEVELOPMENT.md](../docs/DEVELOPMENT.md) and [docs/CALIBRATION.md](../docs/CALIBRATION.md).

AI-assisted pull requests are welcome if you have read, run and tested every line you submit and note the AI tool used in the PR description.

## Licence

Contributions are released under the project's [MIT License](../LICENSE).
