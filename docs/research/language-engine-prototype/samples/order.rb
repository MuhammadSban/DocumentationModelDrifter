# declares the Order sample, the reference program of the language-engine prototype
require "json"
require_relative "base"

module Shop
  class Order < Entity
    class Line
      def qty
        1
      end
    end

    def cancel(reason, code)
      [reason, code]
    end

    def self.find(id)
      nil
    end
  end
end

def notify(order, channel)
  order
end
