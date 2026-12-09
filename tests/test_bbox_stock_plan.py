"""Host-only stock rehearsal: no CAN, target, SDK or shared lease access."""
import unittest

from tools.bbox_controller import Rejected
from tools.bbox_stock_plan import DISK_SHA256, IFS_SHA256, launch_argv, rehearse_preflight


class Stub:
    def __init__(self, fail=None):
        self.calls = []
        self.fail = fail
        self.hashes = 0

    def check(self, step):
        self.calls.append(step)
        return step != self.fail

    def image_hashes(self):
        self.hashes += 1
        step = f"hash-{self.hashes}"
        self.calls.append(step)
        return (IFS_SHA256, DISK_SHA256) if step != self.fail else (IFS_SHA256, "wrong")

    def claim(self):
        return self.check("lease")

    def cleanup(self, step):
        self.calls.append(step)
        if step == self.fail:
            raise OSError("unconfirmed")
        return "populated 0\nfrozen 0\n" if step == "scope_recursive_empty" else True


class TestStockPlan(unittest.TestCase):
    def test_exact_stock_route_and_invalid_paths(self):
        argv = launch_argv("/ifs", "/disk", "/tmp/socket")
        self.assertEqual(argv, (
            "/usr/bin/qemu-system-x86_64", "-machine", "pc", "-accel", "tcg,tb-size=256",
            "-cpu", "max", "-smp", "1", "-m", "512", "-display", "none",
            "-serial", "stdio", "-monitor", "none", "-no-reboot", "-kernel", "/ifs",
            "-drive", "file=/disk,format=raw,if=ide,snapshot=on",
            "-nic", "user,model=virtio-net-pci", "-object", "can-bus,id=canbus0",
            "-device", "kvaser_pci,canbus=canbus0", "-device", "edu,dma_mask=0xffffffff",
            "-qtest", "unix:/tmp/socket,server=on,wait=off",
            "-object", "can-host-socketcan,id=hostcan0,if=vcan1,canbus=canbus0",
        ))
        for bad in ("/" + "x" * 107, "/tmp/a,b", "relative", "/ifs", "/a/../b"):
            with self.subTest(bad=bad), self.assertRaises(Rejected):
                launch_argv("/ifs", "/disk", bad)

    def test_every_gate_and_cleanup_fails_closed(self):
        stub = Stub()
        result = rehearse_preflight(stub)
        self.assertTrue(result["passed"], result)
        before = ["approved_plan", "socket_path_and_caps", "elf_hashes_and_abi", "hash-1", "lease"]
        after = ["hash-2", "empty_qemu_census", "isolated_vcan_and_capture_probe",
                 "stub_executable_overlay", "stub_00ff_readback", "stub_elf_readbacks",
                 "stub_fifo_slog2_events", "stub_identity_and_recorder_status"]
        cleanup = ["join_launcher_qemu_and_children", "scope_recursive_empty",
                   "final_empty_qemu_census", "release_lease", "probe_lease_released"]
        self.assertEqual(stub.calls, before + after + cleanup)
        for group in (before, after, cleanup):
            for step in group:
                with self.subTest(step=step):
                    stub = Stub(step)
                    answer = rehearse_preflight(stub)
                    self.assertFalse(answer["passed"], answer)
                    if group is before:
                        self.assertEqual(stub.calls, before[:before.index(step) + 1])
                    if group is after:
                        self.assertEqual(stub.calls, before + after[:after.index(step) + 1] + cleanup)
                    if group is cleanup:
                        self.assertEqual(stub.calls, before + after + cleanup)
                        self.assertFalse(answer["cleanup"][step])

    def test_missing_cgroup_is_not_verified_cleanup(self):
        stub = Stub()
        stub.cleanup = lambda stage: "" if stage == "scope_recursive_empty" else True
        self.assertFalse(rehearse_preflight(stub)["passed"])
