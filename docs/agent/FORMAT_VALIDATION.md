# Data-format validation

After activating the project toolchain, run the static validator on project-local
files or directories:

```powershell
python tools/validation/validate.py pack companion/src
python -m unittest discover -s tests/validation -v
```

It validates strict JSON (including `.mcmeta` and duplicate-key rejection), TOML
via Python's standard library, vanilla SNBT through the pinned `nbtlib` parser,
and JavaScript syntax with `node --check`. A nonzero exit means a check failed.
Parser dependencies are installed by the project toolchain setup; run that setup
to repair missing tools. The SNBT parser is a third-party implementation, not a
Minecraft runtime or verification of every mod-specific SNBT dialect.

Node checks syntax only. It does not check KubeJS event names, registry IDs,
runtime APIs, mod compatibility or actual game behavior. Such checks remain
pending until the exact integrations are selected and permitted runtime tests
are performed. No game runtime is launched by these commands.
