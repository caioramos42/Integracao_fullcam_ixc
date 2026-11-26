from typing import Callable
from functools import wraps


def logable(log_format: str):
    def iterable(response):
        if isinstance(response, list):
            for item in response:
                iterable(item)
        elif isinstance(response, dict):
            print(
                log_format.format(response=response),
                flush=True
            )
        elif isinstance(response, str):
            print(
                log_format.format(response=response),
                flush=True
            )
            

    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs):
            response = func(*args, **kwargs)
            iterable(response)
            return response
        return wrapper
    return decorator