# TfUtility

[![Validate](https://github.com/eieste/tfutility/actions/workflows/validate.yml/badge.svg)](https://github.com/eieste/tfutility/actions/workflows/validate.yml)


Documentation:

tfutility allows performing commands on terraform/tofu files.
This commands can be different things. Currently, there are possibilities to check if a module block has remote sources.
Or  import or moved blocks have creation dates on them.

It also allows TF-Stack Developers to swap the sources of marked modules.

For all of these Functions, show the Samples Below or read the [Documentation](https://eieste.github.io/tfutility/)



## Setup

### Development with flatdev

The Dev Container uses a published `flatdev` image. Requirements: Linux amd64,
Docker Compose, VS Code with Dev Containers, and the `flatdev` checkout next to
this repository (`../flatdev`). No local image build is configured.

Set `FLATDEV_IMAGE` to the full registry image reference, including a tag or
digest, in the environment used to launch VS Code. For example, after replacing
the placeholder with a real image reference:

```sh
export FLATDEV_IMAGE='<registry>/<namespace>/flatdev:<commit-sha>'
code .
```

Then run **Dev Containers: Rebuild and Reopen in Container**. There is deliberately
no default image reference; Compose fails with an explanation if `FLATDEV_IMAGE`
is unset or empty. The referenced image must include flatdev's CA bootstrap and
the `vscode` user, Python, uv, and make. The current flatdev Dockerfile already
provides these tools; no additional system packages are required for tfutility.

The host initialization refreshes the gateway key via
`python3 ../flatdev/bin/flatdev.py key`, with its runtime directory fixed to
`../flatdev/.runtime`. This directory is mounted read-only; host AI-client
configuration directories and the Docker
socket are not mounted. Without `flatos-ai-key` or a key in the host keyring,
development still works, but flatdev's AI clients cannot make model calls.
The shared key remains in `../flatdev/.runtime/key` after the Dev Container stops;
see flatdev's README for its lifecycle and security limitations. Removing or
refreshing it also affects other containers using the same directory.

The container retains flatdev's entrypoint for CA setup and runs editor commands
as `vscode`. On creation, uv installs the locked development dependencies into `/workspace/.venv` using the
image's `/usr/bin/python3`, rather than the previous Python 3.12 image. The
environment is selected for Python tooling and added to terminal `PATH`.
Project packages are not installed into system Python. Rebuilds can reuse an
existing `.venv` without deleting it. After changing project dependencies, run:

```sh
uv sync --locked --extra dev
```

Run checks inside the container:

```sh
make test
make -C docs html SPHINXOPTS="-W"
pre-commit run --all-files
```

For a local development environment without flatdev, use Python 3.13 or 3.14
and run `make virtualenv`, then `source .venv/bin/activate`. Run `make dist`
to build a wheel and source distribution. The repository tracks `uv.lock` for repeatable development and CI installs. Use uv 0.13.10 or later (CI uses 0.13.10).

To update dependencies intentionally, run `uv lock --upgrade`, review the lockfile diff, then run `uv sync --locked --extra dev`, `make test` and `make audit`.
Use `uv lock --upgrade-package <package>` for focused dependency updates.
The audit checks known advisories for the locked Python dependencies; it does not prove the absence of vulnerabilities.
Root-owned artifacts from the old container, especially `src/tfutility.egg-info`,
can prevent the editable install as `vscode`; correct their ownership on the host
before reopening the container if uv reports a permission or timestamp error.
GitHub Actions and the application Dockerfile remain independent of flatdev.

### Install via PIP

Install tfutility via pip

```
$ pip install tfutility
```
Run tfutility in command line
```
$ tfutility
```
for detailed Examples visit the [Documentation](https://eieste.github.io/tfutility/)

### Use with Docker
```
docker run -it --rm -v $(pwd):/workspace ghcr.io/eieste/tfutility:1.2.1 forcedremotesource /workspace
```

### Use with pre-commit


Create a .pre-commit-config.yaml with the following content.
```yaml

repos:
  - repo: https://github.com/eieste/tfutility/
    rev: 1.1.1
    hooks:
      - id: check-forcedremotesource
      - id: check-importdate
      - id: check-moveddate

```

Its possible to attach the suffix `-docker` to each hook to use precommit docker hooks


### Autocompletion

Run the following command to setup a bash autocompletion for this command

```bash
register-python-argcomplete tfutility > /etc/bash_completion.d/tfutility
```

## Quick-Reference

The following Options are currently available

### @importdate

The importdate decorator should help you to keep your code clean.
You should be able to delete imports after the stack has been successfully rolled out. this decorator is useful to avoid removing import blocks too early or forgetting them

Example:
```terraform

    # @importdate(create="01-12-1970", expire="05-01-1971)
    import {
        ...
    }

```

Execute the following command to check if the import was "expired"
```bash
tfutility importdate /workspace
```

you can also overwrite the expire date with your own duration like:
```bash
tfutility importdate --expire-after 60 /workspace
```
The `--expire-after` value is in days and overrides `expire`. Dates use `DD-MM-YYYY`; a block is expired on its expiry date.

If --allow-failure is not set the Application wil exit with `exitcode` 1
and without --silent it logs all expired imports


### @moveddate

This has the same Reason like @importdate

Decorator in Terraform

```terraform

    # @moveddate(create="01-12-1970", expire="05-01-1971)
    moved {
        ...
    }

```

Execute the following command to check if the moved was "expired"
```bash
tfutility moveddate /workspace
```


### @sourceswap

This command allows to swap between remote and local sources.

```terraform

    # @sourceswap(remote_version="0.0.1", remote_source="example.com/team/examplemodule/aws", local_source="../../examplemodule")
    module "example" {
        source = "../../examplemodule"
    }

```

To Swap all Sources in your workspace you can execute the following command

```bash
tfutility sourceswap --switch-to local /workspace
tfutility sourceswap --switch-to remote /workspace
```

Preview or check without modifying files:

```bash
tfutility sourceswap --switch-to remote --dry-run /workspace
tfutility sourceswap --switch-to remote --diff /workspace
tfutility sourceswap --switch-to remote --check /workspace
```

`--dry-run` and `--diff` display proposed changes. `--check` exits with 1 if
a change is needed. All input files are parsed before writing; changes are
validated and each modified file is replaced atomically. This is not a
transaction across multiple files. Unchanged files are not rewritten.
`@sourceswap` currently requires all three parameters and targets versioned
registry modules.



### @forcedremotesource


Decorator in Terraform

```terraform

    # @forcedremotesource
    module "example" {
        source = "../module"
    }

```

Check decorated modules for remote sources. Registry addresses require a `version`; Git and HTTP sources do not. This is a static check, not a network lookup or full Terraform validation.
```bash
tfutility forcedremotesource /workspace
```

## CLI exit codes

- `0`: successful operation or successful preview.
- `1`: policy violation, invalid source-swap configuration, or changes required in check mode.
- `2`: invalid CLI arguments, unreadable input, or HCL parsing error.

Directory inputs are searched recursively for `.tf` files; hidden paths are
excluded and overlapping inputs are deduplicated. `--allow-failure` suppresses
policy failures, not input/parse errors.

## Project policies and inventory

Run the existing checks together with `tfutility check .`. Use
`--format json` or `--format sarif` for CI, or `tfutility inventory . --format json`
for a read-only module and migration-date report.

Optional `.tfutility.toml` in the working directory:

```toml
rules = ["forcedremotesource", "importdate", "moveddate", "modulepin", "registryhosts"]
all_modules = true
exclude = ["examples/**"]
allowed_hosts = ["registry.terraform.io", "registry.example.com"]

[expire_after]
importdate = 60
moveddate = 90
```

Without configuration, only the three existing checks run. Additional rules
are opt-in. `modulepin` checks exact registry versions and full Git commit IDs,
not HTTP archive integrity. `registryhosts` checks recognized registry hosts.
See [Project Policy](docs/source/users/policy.rst) for semantics and limitations.

Source swaps preserve inline `#` and `//` comments on standalone version
attributes: a temporary `# tfutility:version-comment` marker stores the comment
while local and restores it when switching back to a remote module.
