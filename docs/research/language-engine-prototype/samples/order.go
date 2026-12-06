// declares the Order sample, the reference program of the language-engine prototype
package shop

import (
	"fmt"

	"example.com/shop/base"
)

type Entity struct {
	ID int
}

type Order struct {
	base.Entity
	Lines []Line
}

type Line struct {
	Qty int
}

type Refundable interface {
	Refund(amount int) error
}

func (o *Order) Cancel(reason string, code int) error {
	fmt.Println(reason, code)
	return nil
}

func (o Order) Total() int {
	return len(o.Lines)
}

type Stack[T any] struct {
	items []T
}

func (s *Stack[T]) Push(item T) {
	s.items = append(s.items, item)
}

func Notify(order *Order, channel string) {
	go func() { fmt.Println(order, channel) }()
}
