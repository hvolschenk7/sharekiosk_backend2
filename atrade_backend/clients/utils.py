
class DefaultSyncStatistics(object):
    ADDED = 'added'
    UPDATED = 'updated'
    SKIPPED = 'skipped'
    PROCESSED = 'processed'
    ERRORS = 'errors'


class SyncStatisticsCollector(dict):

    def increment(self, data_point):
        # Increment statistics data point, initializing it if it does not already exist.
        new_val = self.get(data_point, 0) + 1
        self[data_point] = new_val


class ProcessLog(list):

    INFO = 'info'
    WARNING = 'warning'
    ERROR = 'danger'

    def append_message(self, log_level, message):
        return super(ProcessLog, self).append((log_level, message))
