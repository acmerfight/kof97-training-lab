"""Stage one fresh simulator at its first observation while the current one plays."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack


class OpeningPrefetch:
    def __init__(self):
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="opening")
        self.opening = None
        self.future = None

    @staticmethod
    def enter(context):
        with ExitStack() as stack:
            game = stack.enter_context(context)
            return stack.pop_all(), game

    def stage(self, opening, context):
        self.opening = opening
        self.future = self.executor.submit(self.enter, context)

    def take(self, opening, new_context):
        if self.future is not None and self.opening == opening:
            future, self.future = self.future, None
            return future.result()
        self.discard()
        return self.enter(new_context())

    def discard(self):
        if self.future is not None:
            future, self.future = self.future, None
            if not future.cancel():
                stack, _ = future.result()
                stack.close()

    def close(self):
        try:
            self.discard()
        finally:
            self.executor.shutdown()
