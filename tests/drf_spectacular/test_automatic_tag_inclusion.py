import copy

from maykin_common.drf_spectacular.hooks import automatic_tag_inclusion
from maykin_common.drf_spectacular.typing import Schema


def test_compile_tags_within_schema():
    schema: Schema = {
        "paths": {
            "/blackbox": {
                "get": {
                    "tags": ["nurse"],
                },
                "post": {
                    "tags": ["nurse", "friction", "tresher"],
                },
                "put": {"tags": ["friction", "noisefloor", "mantaray"]},
            },
            "/blackbox/kasamaan": {
                "get": {
                    "tags": ["agung", "getting dark", "hide and seek"],
                },
                "post": {
                    "tags": [
                        "hide and seek",
                        "tikbalang",
                        "tiyanak",
                    ],
                },
                "put": {"tags": ["the stars"]},
            },
        }
    }

    updated = automatic_tag_inclusion(schema)

    assert "tags" in updated
    tags = updated["tags"]

    # check that all keys have the value "name"
    assert {key_in_dict for dict_keys in tags for key_in_dict in dict_keys} == {"name"}

    expected_tags_value = [
        {"name": "nurse"},
        {"name": "friction"},
        {"name": "tresher"},
        {"name": "noisefloor"},
        {"name": "mantaray"},
        {"name": "agung"},
        {"name": "getting dark"},
        {"name": "hide and seek"},
        {"name": "tikbalang"},
        {"name": "tiyanak"},
        {"name": "the stars"},
    ]

    # ensure that the ordering is the sames.
    tags.sort(key=lambda x: x["name"])
    expected_tags_value.sort(key=lambda x: x["name"])

    assert tags == expected_tags_value


def test_compile_tags_with_existing_tags():
    schema: Schema = {
        "paths": {
            "/blackbox/kasamaan": {"put": {"tags": ["the stars"]}},
            "/a/place/called/yesterday": {"get": {"tags": ["angel"]}},
        },
        "tags": [
            {"name": "butterfly v.i.p"},
            {"name": "the rain"},
        ],
    }

    updated = automatic_tag_inclusion(schema)

    assert "tags" in updated
    tags = updated["tags"]

    assert tags == [
        {"name": "butterfly v.i.p"},
        {"name": "the rain"},
        {"name": "angel"},
        {"name": "the stars"},
    ]


def test_tags_in_schema_path_remain_the_exact_same():
    schema: Schema = {
        "paths": {
            "/call_of_the_void/": {"get": {"tags": ["End the Earth III"]}},
            "/between_the_candle_and_the_star": {"get": {"tags": ["End the Earth II"]}},
            "/enzyme_x_031": {"get": {"tags": ["End the Earth"]}},
        }
    }
    unaltered_schema = copy.deepcopy(schema)

    updated = automatic_tag_inclusion(schema)

    assert "paths" in updated and "paths" in unaltered_schema
    assert unaltered_schema["paths"] == updated["paths"]
