from m1_vision.line_detector import validate_endpoint_connection


def test_endpoint_connection_at_symbol_boundary():
    bbox = [100, 100, 140, 140]
    assert validate_endpoint_connection((100, 120), (80, 120), bbox)
