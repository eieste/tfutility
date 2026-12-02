"""Strict TOML configuration for project checks."""

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_RULES = ("forcedremotesource", "importdate", "moveddate")
RULES = (*DEFAULT_RULES, "modulepin", "registryhosts")


@dataclass(frozen=True)
class PolicyConfig:
    root: Path
    rules: tuple[str, ...] = DEFAULT_RULES
    exclude: tuple[str, ...] = ()
    all_modules: bool = False
    expire_after: dict[str, int] = field(default_factory=dict)
    allowed_hosts: tuple[str, ...] = ()

    def excludes(self, path: Path) -> bool:
        try:
            relative = path.resolve().relative_to(self.root)
        except ValueError:
            return False
        return any(relative.full_match(pattern) for pattern in self.exclude)


def _strings(value, key):
    if not isinstance(value, list) or not all(
        isinstance(x, str) and x.strip() for x in value
    ):
        raise ValueError(f"{key} must be an array of nonempty strings")
    return tuple(value)


def load_config(path: Path | None = None) -> PolicyConfig:
    if path is None:
        candidate = Path.cwd() / ".tfutility.toml"
        if not candidate.exists():
            return PolicyConfig(Path.cwd())
        path = candidate
    path = path.resolve()
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    unknown = data.keys() - {
        "rules",
        "exclude",
        "all_modules",
        "expire_after",
        "allowed_hosts",
    }
    if unknown:
        raise ValueError(f"Unknown configuration keys: {', '.join(sorted(unknown))}")
    rules = _strings(data.get("rules", list(DEFAULT_RULES)), "rules")
    if set(rules) - set(RULES) or len(set(rules)) != len(rules):
        raise ValueError("rules contains unknown or duplicate rule names")
    exclude = _strings(data.get("exclude", []), "exclude")
    all_modules = data.get("all_modules", False)
    if type(all_modules) is not bool:
        raise ValueError("all_modules must be a boolean")
    expire = data.get("expire_after", {})
    if not isinstance(expire, dict) or any(
        k not in ("importdate", "moveddate") or type(v) is not int or v < 0
        for k, v in expire.items()
    ):
        raise ValueError(
            "expire_after must contain nonnegative integer days for importdate or moveddate"
        )
    hosts = tuple(
        x.lower() for x in _strings(data.get("allowed_hosts", []), "allowed_hosts")
    )
    if "registryhosts" in rules and not hosts:
        raise ValueError("registryhosts requires a nonempty allowed_hosts list")
    return PolicyConfig(path.parent, rules, exclude, all_modules, expire, hosts)
