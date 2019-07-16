from collections.__init__ import Counter


EVENT_TYPE = "event_type"
EVENT_COLOR = "color"
RESULT = "result"


class LogRecordUtils:
    @classmethod
    def filter(cls, records, **kwargs):
        if len(kwargs) == 0:
            return records

        return [record for record in records if kwargs.items() <= vars(record).items()]

    @classmethod
    def enumerate_by(cls, records, search_list):

        if not isinstance(search_list, list):
            raise TypeError(f"Invalid type '{type(search_list)}', expected a list")

        filtered_records = []
        for record in records:
            record_dict = vars(record)
            filtered_records += [
                record_dict[k] for k in record_dict.keys() if k in search_list
            ]

        return Counter(filtered_records)
