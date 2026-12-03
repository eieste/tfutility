===========
Swap Source
===========

Switch decorated modules between a local source and a versioned registry module.

.. code-block:: hcl

   # @sourceswap(remote_source="example.com/team/module/aws", remote_version="1.0", local_source="../module")
   module "example" {
      source = "../module"
   }

Preview changes without writing with ``--dry-run`` or ``--diff``. Use
``--check`` in CI to exit with status 1 when a switch is needed.

.. code-block:: bash

   tfutility sourceswap --switch-to remote --diff .
   tfutility sourceswap --switch-to remote --check .
   tfutility sourceswap --switch-to remote .

Inline ``#`` and ``//`` comments on a standalone version attribute are
retained in a ``# tfutility:version-comment`` marker when switching locally,
and restored to the version attribute when switching back remotely.

All files are checked before modification. Each changed file is replaced
atomically; changes across multiple files are not transactional.

.. argparse::
   :module: tfutility.main
   :func: _get_parser_only
   :prog: tfutility
   :path: sourceswap
