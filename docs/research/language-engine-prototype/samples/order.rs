// declares the Order sample, the reference program of the language-engine prototype
use crate::base::Entity;

pub struct Order {
    pub entity: Entity,
}

pub trait Refundable {
    fn refund(&self, amount: u32);
}

impl Order {
    pub fn cancel(&self, reason: &str, code: u32) -> String {
        format!("{reason}{code}")
    }

    pub async fn save(&mut self) {}
}

impl Refundable for Order {
    fn refund(&self, amount: u32) {
        let _ = amount;
    }
}

pub async fn notify(order: &Order, channel: &str) {
    let _ = (order, channel);
}
