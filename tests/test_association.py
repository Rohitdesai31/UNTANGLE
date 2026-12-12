from m1_vision.association import _center, _distance_to_bbox, _find_io_match


def test_center_calculation():
    assert _center([10, 20, 30, 40]) == (20, 30)


def test_distance_to_bbox():
    assert _distance_to_bbox((15, 15), [10, 10, 20, 20]) == 0
    assert _distance_to_bbox((25, 15), [10, 10, 20, 20]) == 5


def test_exact_io_tag_match():
    assert _find_io_match("LT-101", {"LT-101", "FT-101"}) == ("LT-101", 1.0)


def test_unknown_io_tag():
    assert _find_io_match("LT-999", {"LT-101"}) == (None, 0.0)
