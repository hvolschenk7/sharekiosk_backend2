import pytest


@pytest.fixture
def flattened_data():
    return {
        "field_1": "nesting_value_1",
        "field_2": "nesting_value_2",
        "field_3": "nesting_value_3",
        "field_a": "nested_value_a",
        "nested-field_2": "nested_value_2",
        "field_c": "nested_value_c",
        "related_models_0-field_4": "value_0",
        "related_models_1-field_4": "value_1",
        "related_models_2-field_4": "value_2",
    }


@pytest.fixture
def flattened_data_prefix():
    return {
        "root-field_1": "nesting_value_1",
        "root-field_2": "nesting_value_2",
        "root-field_3": "nesting_value_3",
        "nested-field_a": "nested_value_a",
        "nested-field_2": "nested_value_2",
        "nested-field_c": "nested_value_c",
        "related_models_0-field_4": "value_0",
        "related_models_1-field_4": "value_1",
        "related_models_2-field_4": "value_2",
    }


@pytest.fixture
def form_data():
    return {
        "dummynestingmodel-field_1": "nesting_value_1",
        "dummynestingmodel-field_2": "nesting_value_2",
        "dummynestingmodel-field_3": "nesting_value_3",
        "nested-field_a": "nested_value_a",
        "nested-field_2": "nested_value_2",
        "nested-field_c": "nested_value_c",
        "related_models_0-field_4": "value_0",
        "related_models_1-field_4": "value_1",
        "related_models_2-field_4": "value_2",
    }


@pytest.fixture
def data():
    return {
        "field_1": "nesting_value_1",
        "field_2": "nesting_value_2",
        "field_3": "nesting_value_3",
        "nested": {
            "field_a": "nested_value_a",
            "field_2": "nested_value_2",
            "field_c": "nested_value_c",
        },
        "related_models": [
            {"field_4": "value_0"},
            {"field_4": "value_1"},
            {"field_4": "value_2"},
        ],
    }
