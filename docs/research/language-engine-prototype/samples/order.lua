-- declares the Order sample, the reference program of the language-engine prototype
local base = require("shop.base")

local Order = {}

function Order.cancel(reason, code)
  return reason, code
end

function Order:refund(amount)
  return amount
end

local function helper(value)
  return value
end

function notify(order, channel)
  return helper(order), base, channel
end

return Order
