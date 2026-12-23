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
