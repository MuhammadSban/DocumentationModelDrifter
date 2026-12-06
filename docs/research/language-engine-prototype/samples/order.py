# declares the Order sample, the reference program of the language-engine prototype

import functools

from shop.base import Entity


class Order(Entity):
    class Line:
        def qty(self):
            return 1

    def cancel(self, reason, code):
        return reason, code

    @functools.cache
    def total(self, *, tax=0, **extra):
        return tax


async def notify(order, channel, /, *targets):
    return order, channel, targets
