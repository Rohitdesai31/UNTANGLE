from m3_simplify.svg_generator import escape_xml


def test_svg_escapes_xml_special_characters():
    assert escape_xml('A&B<"') == "A&amp;B&lt;&quot;"
