==============
Project Policy
==============

Run the existing checks together without modifying files:

.. code-block:: bash

   tfutility check .
   tfutility check --format json .
   tfutility check --format sarif . > results.sarif
   tfutility inventory --format json .

By default, ``check`` runs ``forcedremotesource`` on decorated modules and
``importdate`` and ``moveddate`` on every matching block. The individual
commands remain available and do not read project policy configuration.

Configuration
=============

Place ``.tfutility.toml`` in the working directory or specify ``--config``.
The following example opts into additional module policies:

.. code-block:: toml

   rules = ["forcedremotesource", "importdate", "moveddate", "modulepin", "registryhosts"]
   all_modules = true
   exclude = ["examples/**", "**/generated/*.tf"]
   allowed_hosts = ["registry.terraform.io", "registry.example.com"]

   [expire_after]
   importdate = 60
   moveddate = 90

Exclusions are whole-path glob patterns relative to the configuration file's
parent directory. Unknown configuration keys and invalid values are errors.
``all_modules`` extends the remote-source check to undecorated modules.
``expire_after`` overrides explicit expiry dates for the corresponding rule.

``modulepin`` requires exact three-part registry versions or full Git commit
IDs in the source query's ``ref`` parameter. Branches, tags and version ranges
do not satisfy this optional rule. ``registryhosts`` checks recognized registry
addresses against the configured host list. Unqualified registry addresses
are treated as Terraform's default registry for this check. These rules are
static heuristics and do not validate remote repositories or HTTP archives.

Output
======

JSON diagnostics include rule, path, line, block and message. SARIF 2.1.0
reports include rule IDs and source locations for CI integrations.
Exit codes are 0 for success, 1 for policy findings and 2 for input errors.
``--allow-failure`` changes policy findings to exit code 0, but does not
suppress input errors. Machine-readable reports are emitted after a successful
scan; input errors are logged separately.

The inventory lists module sources and versions and import/moved block dates,
including effective expiry and status. It does not remove blocks or access
remote services. Source URLs may contain sensitive data; review inventory
output before sharing it.

.. argparse::
   :module: tfutility.main
   :func: _get_parser_only
   :prog: tfutility
   :path: check

.. argparse::
   :module: tfutility.main
   :func: _get_parser_only
   :prog: tfutility
   :path: inventory
