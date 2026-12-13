from wizq import login_mask


def test_mask_requires_consecutive_positive_checks(monkeypatch):
    checks = iter([True, False, True, True])
    monkeypatch.setattr(login_mask, "login_mask_visible", lambda *_: next(checks))
    monkeypatch.setattr(login_mask.time, "sleep", lambda _: None)
    assert login_mask.wait_for_login_mask(1, 2, lambda: True)


def test_mask_does_not_inspect_invalid_window(monkeypatch):
    def unexpected(*_):
        raise AssertionError("Invalid window")
    monkeypatch.setattr(login_mask, "login_mask_visible", unexpected)
    assert not login_mask.wait_for_login_mask(1, 2, lambda: False)



def test_reference_requires_exact_match(monkeypatch):
    monkeypatch.setattr(login_mask, "login_mask_visible", lambda *_: False)
    monkeypatch.setattr(login_mask, "capture_fingerprint", lambda *_: "reference")
    monkeypatch.setattr(login_mask.time, "sleep", lambda _: None)
    assert login_mask.wait_for_login_mask(1, 2, lambda: True, references=["reference"])



def test_tile_reference_tolerates_small_color_change():
    reference = "tiles2:" + bytes([100] * 1296).hex()
    current = "tiles2:" + bytes([103] * 1296).hex()
    assert login_mask.matches_reference(current, [reference])


def test_tile_reference_rejects_changed_center():
    reference = "tiles2:" + bytes([100] * 1296).hex()
    changed = bytearray([100] * 1296)
    changed[(9 * 24 + 12) * 3] = 180
    assert not login_mask.matches_reference("tiles2:" + changed.hex(), [reference])


def test_tile_reference_rejects_other_screen():
    reference = "tiles2:" + bytes([100] * 1296).hex()
    assert not login_mask.matches_reference("tiles2:" + bytes([140] * 1296).hex(), [reference])
