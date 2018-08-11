import functools
from collections import Counter


class EventLog(list):

    LEVEL_KEY = "level"
    EVENT_KEY = "event"

    INFO = "info"
    WARNING = "warning"
    ERROR = "danger"
    SUCCESS = "success"

    LOG_LEVELS = {INFO: INFO, WARNING: WARNING, ERROR: ERROR, SUCCESS: SUCCESS}

    def validate_level(self, level):
        if level not in self.LOG_LEVELS:
            raise KeyError(f"Invalid log level '{level}'")

    def append(self, object):
        if isinstance(object, dict) and [self.LEVEL_KEY, self.EVENT_KEY] <= list(
            list(object.keys())
        ):
            super(EventLog, self).append(object)
        else:
            raise TypeError(
                f"Only dictionaries that contain '{self.LEVEL_KEY}' and '{self.EVENT_KEY}' can be added to the event log."
            )

    def insert(self, index: int, object):
        raise NotImplementedError(
            "Lines can only be appended to the log, not inserted."
        )

    def log(self, level, event, **kwargs):
        self.validate_level(level)
        return self.append({self.LEVEL_KEY: level, self.EVENT_KEY: event, **kwargs})

    def filter_by(self, level=None, event=None, **kwargs):
        if level is None and event is None and len(kwargs) == 0:
            return self

        search_dict = {}

        if level is not None:
            self.validate_level(level)
            search_dict[self.LEVEL_KEY] = level

        if event is not None:
            search_dict[self.EVENT_KEY] = event

        search_dict = {**search_dict, **kwargs}
        return [event for event in self if search_dict.items() <= event.items()]

    def enumerate_by(self, search_list):

        if not isinstance(search_list, list):
            raise TypeError(f"Invalid type '{type(search_list)}', expected a list")

        filtered_events = []
        for event in self:
            filtered_events += [event[k] for k in event.keys() if k in search_list]

        return Counter(filtered_events)


def rgetattr(obj, attr, *args):
    def _getattr(obj, attr):
        return getattr(obj, attr, *args)

    return functools.reduce(_getattr, [obj] + attr.split("."))
