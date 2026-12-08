import unittest

from tools.bbox_controller import Action, Controller, DRIVER, Identity, NS, Rejected

BASE = Identity(12, 12, 13, DRIVER)
NEW = Identity(15, 15, 13, DRIVER)
END = "SEND_COMPLETE count=2000 nominal_hz=200 interface=vcan1\n"
STEP = 5_000_000


def row(seq, cid=123):
    stamp = seq * 5000 + (1 if cid == 124 else 0)
    return f"({1+stamp//1000000}.{stamp%1000000:06}) vcan1 {cid}#{seq.to_bytes(4, 'little').hex()}"


def start():
    c = Controller()
    c.capture_ready(0, BASE, capture_pid=99, alive=True, diagnostics="")
    c.sender_started(0)
    return c


def warm(c, n=20):
    action = None
    for i in range(n):
        c.capture_row(i*STEP, row(i))
        action = c.capture_row(i*STEP+1000, row(i, 124)) or action
    return action


def trigger(c):
    return c.rechecked(NS//10, 1, BASE, sender_alive=True, capture_alive=True)


class TestController(unittest.TestCase):
    def test_full_timed_fixture(self):
        c = start()
        self.assertEqual(warm(c), Action("recheck_identity", 1, 4*NS))
        action = trigger(c)
        self.assertEqual((action.kind, action.token, action.pid), ("single_trigger", 2, 12))
        c.trigger_ack(NS//10+1, 2, 0)
        self.assertIsNone(c.status(NS//10+2, 2, ready=False))
        for i in range(20, 2000):
            t = i*STEP+10_000_000
            c.capture_row(t, row(i))
            if i >= 31:
                c.capture_row(t+1000, row(i, 124))
            if i == 31:
                self.assertEqual(c.status(t+2000, 4, ready=True).kind, "confirm_replacement")
                c.confirmed(t+3000, 3, NEW)
        c.sender_exit(10*NS+10_000_000, 0, END)
        self.assertEqual(c.finish_capture(10*NS+11_000_000, stopped_as_expected=True,
                                         diagnostics="", drops=0),
                         {"scope":"controller gates only","stimulus":2000,"echoes":1989,
                          "old_pid":12,"new_pid":15})

    def test_warmup_sequence_edge_and_timed_expiry(self):
        c = start()
        for i in range(400):
            c.capture_row(i*STEP, row(i))
        with self.assertRaises(Rejected):
            c.capture_row(400*STEP-1, row(400))
        self.assertFalse(c.trigger_issued)
        c = start()
        with self.assertRaisesRegex(Rejected, "warmup deadline"):
            c.tick(2*NS)

    def test_boundary_warmup_then_late_recheck(self):
        c = start()
        for i in range(400):
            c.capture_row(i*STEP, row(i))
            if i >= 380:
                a = c.capture_row(i*STEP+1000, row(i, 124))
        self.assertEqual(a.kind, "recheck_identity")
        for i in range(400, 800):
            c.capture_row(i*STEP, row(i))
        with self.assertRaises(Rejected):
            c.capture_row(4*NS-1, row(800))
        self.assertFalse(c.trigger_issued)

    def test_recheck_identity_and_health_fail_closed(self):
        for ident, sender, capture in [(NEW, True, True), (BASE, False, True),
                                      (BASE, True, False),
                                      (Identity(12, 14, 13, DRIVER), True, True)]:
            c = start()
            warm(c)
            with self.assertRaises(Rejected):
                c.rechecked(NS//10, 1, ident, sender_alive=sender, capture_alive=capture)
            self.assertFalse(c.trigger_issued)

    def test_ack_lost_and_no_retry(self):
        c = start()
        warm(c)
        action = trigger(c)
        with self.assertRaisesRegex(Rejected, "acknowledgment timeout"):
            c.tick(action.deadline_ns)
        with self.assertRaises(Rejected):
            trigger(c)
        self.assertTrue(c.trigger_issued)
        self.assertFalse(c.trigger_acknowledged)

    def test_detection_only_is_terminal_on_error_or_timeout(self):
        for status in (True, False):
            c = start()
            warm(c)
            trigger(c)
            c.trigger_ack(NS//10+1, 2, 0)
            with self.assertRaises(Rejected):
                if status:
                    c.status(NS//10+2, 5, ready=False)
                else:
                    c.tick(c.recovery_deadline)
            self.assertIsNone(c.replacement)
            with self.assertRaises(Rejected):
                trigger(c)

    def test_capture_fails_on_wrong_interface_duplicate_or_drop(self):
        for bad in [row(0).replace("vcan1", "eth0"), row(1), row(0, 124), "DROPCOUNT: 1"]:
            c = start()
            with self.assertRaises(Rejected):
                c.capture_row(0, bad)
        c = start()
        c.capture_row(0, row(0))
        with self.assertRaises(Rejected):
            c.capture_row(1, row(0))
        c = start()
        warm(c)
        with self.assertRaises(Rejected):
            c.capture_fault(NS//10)

    def test_replacement_and_final_count_mismatch(self):
        for ident in [BASE, Identity(15, 15, 16, DRIVER)]:
            c = start()
            warm(c)
            trigger(c)
            c.trigger_ack(NS//10+1, 2, 0)
            c.status(NS//10+2, 4, ready=True)
            with self.assertRaises(Rejected):
                c.confirmed(NS//10+3, 3, ident)
        c = start()
        warm(c)
        trigger(c)
        c.trigger_ack(NS//10+1, 2, 0)
        c.status(NS//10+2, 4, ready=True)
        c.confirmed(NS//10+3, 3, NEW)
        c.sender_exit(10*NS, 0, END)
        with self.assertRaisesRegex(Rejected, "capture incomplete"):
            c.finish_capture(10*NS+1, stopped_as_expected=True, diagnostics="", drops=0)
