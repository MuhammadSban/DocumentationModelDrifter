// declares the Order sample, the reference program of the language-engine prototype
package shop

import shop.base.Entity

trait Refundable {
  def refund(amount: Int): Unit
}

class Order(val id: Int) extends Entity with Refundable {
  class Line(val qty: Int)

  def cancel(reason: String, code: Int): String = reason + code

  def refund(amount: Int): Unit = ()
}

object Order {
  def find(id: Int): Option[Order] = None
}
