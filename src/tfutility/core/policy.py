"""Reusable static checks, independent of CLI and output format."""

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs


@dataclass(frozen=True)
class Diagnostic:
    rule: str
    path: str
    line: int
    block: str
    message: str


def diagnostic(block, rule, message):
    return Diagnostic(rule, str(block.tffile.path), block.start, block.id, message)


def source_type(source):
    if not isinstance(source, str) or not source.strip():
        return "missing"
    address = source.strip().split("::", 1)[-1]
    if address.startswith((".", "/", "\\", "~", "file:", "${")) or re.match(
        r"^[A-Za-z]:[\\/]", address
    ):
        return "local"
    if (
        source.startswith("git::")
        or address.startswith(("git@", "git://", "ssh://"))
        or re.match(r"^(github\.com|bitbucket\.org)/", address)
        or re.search(r"\.git(?:[/?#]|$)", address)
    ):
        return "git"
    parts = source.split("//", 1)[0].split("/")
    if (
        "::" not in source
        and all(re.fullmatch(r"[A-Za-z0-9_.-]+", part) for part in parts)
        and (
            (len(parts) == 3 and "." not in parts[0])
            or (len(parts) == 4 and "." in parts[0])
        )
    ):
        return "registry"
    if address.startswith(("https://", "http://")):
        return "http"
    return "other"


def registry_host(source):
    parts = source.split("//", 1)[0].split("/")
    return parts[0].lower() if len(parts) == 4 else "registry.terraform.io"


def remote_rule(block, *, all_modules=False):
    if not (
        block.has_decorator("forcedremotesource")
        or all_modules
        and block.id.startswith("module.")
    ):
        return
    path = f"{block.tffile.path}:{block.start}"
    if not block.id.startswith("module."):
        yield diagnostic(
            block,
            "forcedremotesource",
            f"The decorator @forcedremotesource can only be applied to modules: {path}",
        )
        return
    kind = source_type(block.content.get("source"))
    if kind in {"missing", "local"}:
        yield diagnostic(
            block, "forcedremotesource", f"Module Block has no Remote Source in {path}"
        )
    elif kind == "registry" and not block.content.get("version"):
        yield diagnostic(
            block,
            "forcedremotesource",
            f"Module Block had no Version Defined in {path}",
        )


def date_rule(block, name, *, expire_after=None, today=None):
    if block.id != name.removesuffix("date"):
        return
    path = f"{block.tffile.path}:{block.start}"
    dec = block.get_decorator(name)
    if dec is None:
        yield diagnostic(
            block,
            name,
            f"Missing {name} Decorator above block '{block.id}' in file {path}",
        )
        return
    try:
        expires = expiry_date(dec, expire_after)
    except (ValueError, OverflowError) as exc:
        yield diagnostic(block, name, f"Invalid {name} date in {path}: {exc}")
        return
    if expires is not None and (today or date.today()) >= expires:
        yield diagnostic(block, name, f"{name} Block expired in file: {path}")


def expiry_date(dec, expire_after=None):
    created = datetime.strptime(dec.parameter("create") or "", "%d-%m-%Y").date()
    if expire_after is not None:
        return created + timedelta(days=expire_after)
    if dec.parameter("expire"):
        return datetime.strptime(dec.parameter("expire"), "%d-%m-%Y").date()
    return None


def pin_rule(block):
    if not block.id.startswith("module."):
        return
    source = block.content.get("source")
    kind = source_type(source)
    version = block.content.get("version")
    if kind == "registry" and (
        not isinstance(version, str)
        or not re.fullmatch(
            r"(?:=\s*)?\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?",
            version.strip(),
        )
    ):
        yield diagnostic(
            block, "modulepin", "Registry module requires an exact version"
        )
    elif kind == "git":
        # Git tags and branches can move; require a complete commit ID.
        query = source.partition("?")[2].partition("#")[0]
        refs = parse_qs(query).get("ref", [])
        if len(refs) != 1 or not re.fullmatch(
            r"[0-9a-fA-F]{40}|[0-9a-fA-F]{64}", refs[0]
        ):
            yield diagnostic(
                block, "modulepin", "Git module requires a full commit ID in ref"
            )


def hosts_rule(block, allowed_hosts):
    if not block.id.startswith("module."):
        return
    source = block.content.get("source")
    if source_type(source) == "registry" and registry_host(source) not in allowed_hosts:
        yield diagnostic(
            block,
            "registryhosts",
            f"Registry host is not allowed: {registry_host(source)}",
        )
