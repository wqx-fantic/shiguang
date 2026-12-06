from app.services.ai.tool_leak import TextGate, is_leaked_tool_call, leaked_tool_name, strip_leak

_SAMPLE = """< | | DSML | | calls>
< | | DSML | | invoke
name="get_water_intake" >
</ | | DSML | | invoke>
</ | | DSML | | calls>"""


def test_screenshot_markup_maps_to_real_tool():
    assert is_leaked_tool_call(_SAMPLE)
    assert leaked_tool_name(_SAMPLE) == "get_water_stats"
    assert strip_leak(_SAMPLE) == ""


def test_normal_answer_is_left_alone():
    text = "今天喝了 800 毫升，还没到目标。"
    assert not is_leaked_tool_call(text)
    gate = TextGate()
    assert gate.push(text) == [text]
    assert gate.finish() == ""


def test_gate_holds_back_leaked_markup():
    gate = TextGate()
    assert gate.push(_SAMPLE) == []
    assert gate.finish() == ""
    assert gate.hiding
