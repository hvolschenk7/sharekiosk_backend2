import json

from collections.abc import MutableMapping


class doubleQuoteDict(dict):
    def __str__(self):
        return json.dumps(self)

    def __repr__(self):
        return json.dumps(self)


def _flatten_dict_gen(d, parent_key, sep):
    for k, v in d.items():
        new_key = parent_key + sep + k if parent_key else k
        if isinstance(v, MutableMapping):
            yield from flatten_dict(v, new_key, sep=sep).items()
        else:
            yield new_key, v


def flatten_dict(d: MutableMapping, parent_key: str = '', sep: str = '_'):
    return dict(_flatten_dict_gen(d, parent_key, sep))


def map_response_to_dict(response_data):
    """
    A function that converts the response from the encumbrances API to the serializable format.

    The response keys are mapped to the serializable keys in the model.
    :param response_data:
    :return: serializable dictionary
    """
    mapping_dictionary = {
        'id': 'registry_id',
        'date_from': 'date_from',
        'date_to': 'date_to',
        'sessionary_details': 'sessionary_details',
        'sessionary_phone': 'sessionary_phone',
        'status': 'status',
        'create_ts': 'created_ts',
        'update_ts': 'updated_ts',
        'items_account': 'account',
        'items_sec_id': 'security_id',
        'items_qty': 'quantity'
    }
    response_data['items'] = response_data['items'][0]
    flattened = flatten_dict(response_data)
    flattened.pop('items_account_raw_id')
    flattened.pop('items_id')
    final = dict([(mapping_dictionary.get(key), value) for key, value in flattened.items()])
    return doubleQuoteDict(final)
