class DefaultSyncStatistics(object):
    ADDED = "added"
    UPDATED = "updated"
    SKIPPED = "skipped"
    PROCESSED = "processed"
    ERRORS = "errors"


class SyncStatisticsCollector(dict):
    def increment(self, data_point):
        # Increment statistics data point, initializing it if it does not already exist.
        new_val = self.get(data_point, 0) + 1
        self[data_point] = new_val


class ProcessLog(list):

    INFO = "info"
    WARNING = "warning"
    DANGER = "danger"
    ERROR = "error"

    LOG_LEVELS = {INFO: INFO, WARNING: WARNING, DANGER: DANGER, ERROR: DANGER}

    def append(self, *args, **kwargs):
        if len(args) is 1 and type(args[0]) is tuple:
            return self.append_message(args[0][0], args[0][1])
        else:
            raise ValueError("*args must be a tuple containing (log_level, message)")

    def append_message(self, log_level, message):
        try:
            return super(ProcessLog, self).append((self.LOG_LEVELS[log_level], message))
        except KeyError as e:
            raise KeyError(
                f"Unknown log level '{log_level}'. Expected one of {[*self.LOG_LEVELS]}"
            ) from e
