"""Positive host teardown gate; never acquires or releases a lease."""
import re
from pathlib import Path


def pid_birth(pid):
    """Linux /proc identity; a zombie still has its original start time."""
    try:
        return int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19])
    except FileNotFoundError:
        return None


def positively_reaped(request, started, terminal, stop, result, identities, *,
                      cgroup_root=Path("/sys/fs/cgroup"), birth=pid_birth):
    """Require an external stop observer and a complete caller-supplied census.

    Evidence must come from the privately owned attempt, not a guest or a
    detached worker's success assertion. The lane supplies the census roles.
    """
    unit = request.get("unit")
    rel = started.get("cgroup")
    pid = started.get("pid")
    if (not isinstance(unit, str) or not re.fullmatch(r"qnx-run-[a-f0-9]{32}\.service", unit)
            or not isinstance(rel, str) or not rel.startswith("/") or rel.startswith("//")
            or ".." in Path(rel).parts or Path(rel).name != unit
            or type(pid) is not int or pid < 2 or started.get("populated") is not True
            or set(terminal) != {"SERVICE_RESULT", "EXIT_CODE", "EXIT_STATUS"}
            or not all(isinstance(value, str) and value for value in terminal.values())
            or stop != {"cgroup": rel, "verifier_only": True}
            or result.get("unit") != unit or result.get("terminal") != terminal
            or result.get("subtree_empty") is not True or str(pid) not in identities):
        return False
    scope = cgroup_root / rel.lstrip("/")
    # stat rather than exists: inaccessible scope is not proof of absence.
    try:
        scope.stat()
    except FileNotFoundError:
        pass
    else:
        return False
    for key, tick in identities.items():
        if (not isinstance(key, str) or not re.fullmatch(r"[1-9][0-9]{0,9}", key)
                or int(key) < 2 or type(tick) is not int or tick <= 0
                or birth(int(key)) == tick):
            return False
    return True
