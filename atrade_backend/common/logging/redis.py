"""
Loosely based on https://bitbucket.org/vinay.sajip/logutils/src/99531cde4d3b6870e55f891e68fdc1e702f9b4d8/logutils/redis.py?at=default&fileviewer=file-view-default
"""
import logging

try:
    import cPickle as pickle
except ImportError:
    import pickle


class RedisHandler(logging.Handler):
    """
    A Handler implementation which pushes pickled
    records to a Redis queue using a specified key.

    :param key: The key to use for the queue. Defaults to
                "python.logging".
    :param redis: If specified, this instance is used to
                  communicate with a Redis instance.
    :param limit: If specified, the queue is restricted to
                  have only this many elements.
    """

    def __init__(
        self,
        key="python.logging",
        redis=None,
        level=logging.NOTSET,
        limit=0,
        target=None,
        flush_on_close=True,
    ):
        if redis is None:
            from redis import Redis

            redis = Redis()

        self.redis = redis
        self.key = key

        assert limit >= 0
        self.limit = limit
        self.target = target
        self.flush_on_close = flush_on_close

        super(RedisHandler, self).__init__(level=level)

    def set_target(self, target):
        self.target = target

    def _prepare(self, record):
        """
        Prepares a record for queuing. The object returned by this method is
        enqueued.

        The base implementation formats the record to merge the message
        and arguments, and removes unpickleable items from the record
        in-place.

        You might want to override this method if you want to convert
        the record to a dict or JSON string, or send a modified copy
        of the record while leaving the original intact.
        """
        # The format operation gets traceback text into record.exc_text
        # (if there's exception data), and also puts the message into
        # record.message. We can then use this to replace the original
        # msg + args, as these might be unpickleable. We also zap the
        # exc_info attribute, as it's no longer needed and, if not None,
        # will typically not be pickleable.
        self.format(record)
        record.msg = record.message
        record.args = None
        record.exc_info = None
        record = pickle.dumps(vars(record))
        return record

    def emit(self, record):
        record = self._prepare(record)
        self.redis.rpush(self.key, record)
        if self.limit:
            self.redis.ltrim(self.key, -self.limit, -1)

    def flush(self):
        self.acquire()

        records = []

        while True:
            record = self.redis.lpop(self.key)
            if not record:
                break
            record = pickle.loads(record)
            record = logging.makeLogRecord(record)
            if self.target is not None:
                self.target.handle(record)
            records.append(record)

        self.release()
        return records

    def close(self):
        self.acquire()
        try:
            if self.flush_on_close:
                self.flush()
                self.target = None
            logging.Handler.close(self)
        finally:
            self.release()
