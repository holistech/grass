"""Test the refusals of t.rast.univar"""

import pytest

from grass.temporal.testing.readback import message
from grass.tools import ToolError


def _refused(tools, **options):
    with pytest.raises(ToolError) as error:
        tools.t_rast_univar(**options)
    return message(error.value)


def test_an_unknown_input_is_refused(tools):
    text = _refused(tools, input="uv_missing")

    assert "Space time dataset <uv_missing> of type <strds> not found" in text


def test_zones_must_be_an_integer_map(tools, values):
    text = _refused(tools, input=values, zones="uv_3")

    assert "Zoning raster must be of type CELL" in text


def test_unknown_zones_are_refused(tools, values):
    text = _refused(tools, input=values, zones="uv_no_zones")

    assert "uv_no_zones" in text


def test_a_where_with_a_syntax_error_is_reported_as_a_message(tools, values):
    text = _refused(tools, input=values, where="nonsense =")

    assert "Traceback" not in text
    assert "Invalid where condition <nonsense =>" in text
    assert "syntax error" in text
