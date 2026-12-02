terraform {
  required_version = ">= 1.5"
  required_providers {
    example = {
      source  = "example/example"
      version = "~> 1.0"
    }
  }
}

variable "enabled" {
  type    = bool
  default = true
}

locals {
  settings = { source = "unchanged", version = "unchanged" }
  names    = [for x in ["a", "b"] : upper(x)]
  message  = <<-EOT
    source = "not an attribute"
    ${join(",", local.names)}
  EOT
}

# @forcedremotesource
# @sourceswap(remote_source="example.com/team/module/aws", remote_version="2.0", local_source="../module")
module "alpha" {
  source = "../module" # keep source comment
  settings = local.settings
  enabled  = var.enabled ? true : false
}

resource "example_resource" "demo" {
  name = "example"
  dynamic "setting" {
    for_each = local.names
    content {
      value = setting.value
    }
  }
}

# @sourceswap(remote_source="example.com/team/other/aws", remote_version="3.0", local_source="../other")
module "beta" { source = "../other" }

# @importdate(create="01-01-2024")
import {
  to = example_resource.demo
  id = "demo"
}

# @moveddate(create="01-01-2024")
moved {
  from = example_resource.old
  to   = example_resource.demo
}

output "name" {
  value = example_resource.demo.name
}
