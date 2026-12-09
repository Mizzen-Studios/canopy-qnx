"""Stock launch argument and host-fixture preflight contract; never runs QEMU."""
import re
from pathlib import PurePosixPath

from tools.bbox_rehearsal import require
from tools.bbox_stock_observe import scope_empty

IFS_SHA256 = "764e7e9f3ffcb74e851dce896a513c85abe16589d918937f3ba5157891882a22"
DISK_SHA256 = "59269af3ae940d2e520271e8b2e989cc8de5918c8e6cf283bc88cfd734c30951"


def launch_argv(ifs, disk, qtest):
    for path in (ifs, disk, qtest):
        require(type(path) is str and PurePosixPath(path).is_absolute()
                and ".." not in PurePosixPath(path).parts
                and re.fullmatch(r"/[a-zA-Z0-9_./-]+", path), "invalid stock path")
    require(len(qtest.encode()) <= 107, "qtest UNIX path too long")
    require(len({ifs, disk, qtest}) == 3, "aliased stock paths")
    return (
        "/usr/bin/qemu-system-x86_64", "-machine", "pc", "-accel", "tcg,tb-size=256",
        "-cpu", "max", "-smp", "1", "-m", "512", "-display", "none",
        "-serial", "stdio", "-monitor", "none", "-no-reboot", "-kernel", ifs,
        "-drive", f"file={disk},format=raw,if=ide,snapshot=on",
        "-nic", "user,model=virtio-net-pci", "-object", "can-bus,id=canbus0",
        "-device", "kvaser_pci,canbus=canbus0", "-device", "edu,dma_mask=0xffffffff",
        "-qtest", f"unix:{qtest},server=on,wait=off",
        "-object", "can-host-socketcan,id=hostcan0,if=vcan1,canbus=canbus0",
    )


def rehearse_preflight(stub):
    """Exercise gate order and failures. Stub has no production implementation."""
    steps = []
    error = None
    cleanup = {}
    held = False
    pins = (IFS_SHA256, DISK_SHA256)
    try:
        for step in ("approved_plan", "socket_path_and_caps", "elf_hashes_and_abi"):
            require(stub.check(step) is True, step)
            steps.append(step)
        require(stub.image_hashes() == pins, "pins before lease")
        steps.append("pins before lease")
        require(stub.claim() is True, "lease unavailable")
        held = True
        require(stub.image_hashes() == pins, "pins under lease")
        steps.append("pins under lease")
        for step in ("empty_qemu_census", "isolated_vcan_and_capture_probe",
                     "stub_executable_overlay", "stub_00ff_readback", "stub_elf_readbacks",
                     "stub_fifo_slog2_events", "stub_identity_and_recorder_status"):
            require(stub.check(step) is True, step)
            steps.append(step)
    except Exception as exc:
        error = str(exc) or type(exc).__name__
    finally:
        if held:
            for name, predicate in (
                ("join_launcher_qemu_and_children", lambda value: value is True),
                ("scope_recursive_empty", scope_empty),
                ("final_empty_qemu_census", lambda value: value is True),
                ("release_lease", lambda value: value is True),
                ("probe_lease_released", lambda value: value is True),
            ):
                try:
                    cleanup[name] = bool(predicate(stub.cleanup(name)))
                except Exception:
                    cleanup[name] = False
    return {"mode": "HOST_SYNTHETIC", "passed": error is None and bool(cleanup)
            and all(cleanup.values()), "error": error, "steps": steps, "cleanup": cleanup}
