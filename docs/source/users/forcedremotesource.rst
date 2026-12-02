====================
Forced Remote Source
====================

The ``@forcedremotesource`` decorator checks decorated module blocks for a
remote source. Registry addresses must also declare a version. Git and HTTP
sources do not require a registry version. This is a static policy check,
not a network lookup or complete Terraform validation.

.. code-block:: hcl

   # @forcedremotesource
   module "samplemodule" {
      source = "hashicorp/consul/aws"
      version = "1.0.0"
   }

A local path such as ``../module`` violates this policy.

.. code-block:: bash

   tfutility forcedremotesource test.tf

Use ``--silent`` to suppress log output or ``--allow-failure`` to suppress
policy failure exit status. Input and parsing failures still return nonzero.

.. argparse::
   :module: tfutility.main
   :func: _get_parser_only
   :prog: tfutility
   :path: forcedremotesource
