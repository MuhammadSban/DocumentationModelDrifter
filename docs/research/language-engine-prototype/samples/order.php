<?php
// declares the Order sample, the reference program of the language-engine prototype

namespace Shop;

require_once 'base.php';

use Shop\Base\Entity;

interface Refundable
{
    public function refund($amount);
}

class Order extends Entity implements Refundable
{
    public function cancel($reason, $code)
    {
        return $reason . $code;
    }

    public function refund($amount)
    {
        return $amount;
    }

    public static function find(int $id): ?Order
    {
        return null;
    }
}

function notify($order, $channel)
{
    return $order;
}
