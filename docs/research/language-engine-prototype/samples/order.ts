// declares the Order sample, the reference program of the language-engine prototype
import { Entity } from "./base";

export interface Refundable {
  refund(amount: number): void;
}

export class Order extends Entity implements Refundable {
  cancel(reason: string, code: number): string {
    return reason + code;
  }

  refund(amount: number): void {}

  async save(): Promise<void> {}
}

export async function notify(order: Order, channel?: string): Promise<void> {}

export const total = (order: Order): number => 0;
