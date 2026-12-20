---
title: "Domain model vs. ERD"
date: 2026-12-18
slug: domain-model-vs-erd
categories: ["software engineering", "architecture"]
description: "A database schema records how data is stored. A domain model decides what the business allows to happen. Let one stand in for the other, and business rules lose their home while every storage change turns into a business change."
ai_assisted: true
---

<p class="lede">A database schema records how data is stored while a domain
model decides what the business allows to happen. Let one stand in for the
other, and business rules lose their home while every storage change turns into
a business change.</p>

{{< diagram file="domain-model-vs-erd/00-hybrid-vs-domain.svg" />}}

<p class="part-label">Part 1</p>

## What goes wrong when the two models merge

If you already build systems with Clean Architecture or Hexagonal Architecture,
you know how to separate layers. Yet many teams still end up with a domain
model that mirrors their database tables: one class per table, one field per
column, and a public setter for each. That model works at first. As business
rules pile up, it fails in two ways.

**Business rules have no single home.** Take the rule that an order in an
ordering system needs at least one line before it is placed. A table-shaped
`Order` has a `status` field and a raw `set_status()` setter. You can still put
a check on `Order`, but `Order` cannot enforce it. Any caller can bypass it
through `set_status()`. In practice, the check moves out into each use case
that places orders. In Figure 1, `PlaceOrderUseCase` checks the lines before it
sets the status, but `ImportOrdersUseCase`, which the CLI worker runs, sets the
status directly. Nothing stops it, and the database stores a placed order with
no lines. When `set_status()` is gone and the rule lives inside `Order.place()`
instead, every caller goes through the same check.

{{< diagram file="domain-model-vs-erd/01-rule-without-a-home.svg" id="figure-1" >}}
**Figure 1.** A rule with no home. On the left, each use case must remember the check, and the one that forgets stores an impossible order. On the right, the rule lives in `Order.place()`, so every caller gets it.
{{< /diagram >}}

**Storage changes become business-logic changes.** When the classes are the
tables, the schema is the model's public interface. Suppose the team moves the
four `ship_*` columns out of `orders` into a restricted `order_addresses`
table, so analytics queries can read `orders` without access to customer PII.
In a table-shaped model, `Order` loses those fields, a new `OrderAddress`
entity appears, and every use case and test that reads the address must now
load it. Saving an order must write two entities. No business rule changed, and
no column mapping can hide a table split. With a separate domain model, `Order`
keeps `shipping_address: Address`, and only `SqlOrderAdapter` changes: it joins
the two tables on load and writes both in one transaction, as Figure 2 shows.

{{< diagram file="domain-model-vs-erd/02-schema-change-ripple.svg" id="figure-2" >}}
**Figure 2.** The same table split in both designs. When the classes are the tables, the change spreads to `Order`, a new `OrderAddress` entity, and every reader of the address. With a separate domain model, it stops at the adapter.
{{< /diagram >}}

Both problems have one fix: keep the domain model and the ERD apart, each in
its own layer. Figure 3 shows where each one lives in Hexagonal Architecture.

{{< diagram file="domain-model-vs-erd/03-hexagonal-layers.svg" id="figure-3" >}}
**Figure 3.** In Hexagonal Architecture, the domain model lives inside the domain core and the physical ERD belongs to the persistence adapter. Source dependencies point inward: the adapter implements a port that the core owns.
{{< /diagram >}}

> **Core architectural rule.** The physical ERD is an implementation detail of
> a driven persistence adapter. Keep database dependencies outside the domain
> core so storage choices do not dictate business behavior.

When you keep those two concerns separate, `PlaceOrderUseCase` talks only to
the `Order` aggregate and the `OrderRepository` port. `SqlOrderAdapter`
implements that port and translates between domain objects and SQL rows.
Neither side needs to mirror the other.

## Why the two models are easy to confuse

Knowing these costs does not stop teams from merging the two models. The
confusion usually comes from two places.

First, the word **entity** carries four different meanings across software
design. In an ERD, an entity is a category of stored data such as `Order`. In
Domain-Driven Design, an entity is an object defined by its identity rather
than its attributes: an order stays the same order as lines are added, and two
orders with identical contents are still two orders. In Clean Architecture, an
entity holds core business rules. In an ORM framework, an `@Entity` class maps
directly to a database table. When teams
place ORM-annotated classes inside the domain core, table structure quietly
becomes the domain model.

Second, most engineers learn relational modeling before domain modeling. When
you open a blank whiteboard, drawing tables with primary keys and foreign keys
feels fast and familiar. That habit works well for storage design, because
relational databases optimize for data integrity, normalization, and query
paths. A domain model solves a different problem. It organizes business
concepts, valid operations, and invariants so that illegal states cannot
happen.

## Why a conceptual ERD is not a domain model

Engineers often think of an ERD as a diagram of SQL tables, yet data modeling
actually has three levels. A **conceptual ERD** names business concepts and
their relationships. A **logical ERD** adds normalized attributes and keys
without choosing a database engine. A **physical ERD** maps those records to
concrete tables, column types, foreign keys, and indexes.

The confusion that is hardest to spot happens between a conceptual ERD and a
domain model diagram. Both diagrams can show the exact same nouns, such as
`Order` and `OrderLine`. The difference lies in what each model answers. A
conceptual ERD describes only static data and cardinality. A domain model
defines **operations**, **state transitions**, and **invariants** (business
rules that must stay true after every valid change).

{{< diagram file="domain-model-vs-erd/04-modeling-levels.svg" id="figure-4" >}}
**Figure 4.** The smallest `Order` example at each level. Each ERD level adds storage detail to the same two nouns. Only the domain model adds operations, `add_line()` and `place()`, and a rule that must hold: `place()` needs at least one line.
{{< /diagram >}}

## Example: the Ordering context

To show how the two models diverge, this guide builds every diagram from one
**bounded context** named `Ordering`. It covers an order from the moment a
customer starts one until it is placed or cancelled. A customer opens a draft
order, adds and removes products, and gives a shipping address. Placing the
order commits to it. A placed order can still be cancelled, but it can no
longer be edited. Customer profiles and the product catalog belong to other
contexts.

<aside>
<p><strong>Bounded context.</strong> A bounded context defines the boundary where one domain model and one shared vocabulary apply. Two contexts can use the word <code>Order</code> with different meanings, so each context owns its own model.</p>
</aside>

Instead of starting with tables, start with the business rules that the
`Ordering` context must enforce:

<ul class="plain-list">
<li id="r1"><strong>R1.</strong> Only a <code>Draft</code> order accepts <code>add_line()</code> and <code>remove_line()</code>.</li>
<li id="r2"><strong>R2.</strong> <code>add_line()</code> requires a positive <code>quantity</code> and a <code>unit_price</code> in the order's <code>currency</code>.</li>
<li id="r3"><strong>R3.</strong> A <code>Draft</code> order can have zero lines. <code>place()</code> requires one line or more.</li>
<li id="r4"><strong>R4.</strong> <code>total()</code> equals the sum of every <code>line_total()</code> (<code>quantity</code> times <code>unit_price</code>). Callers cannot set the total directly.</li>
<li id="r5"><strong>R5.</strong> Only a <code>Placed</code> order accepts <code>cancel()</code>. A <code>Cancelled</code> order accepts no operations.</li>
</ul>

Figure 5 draws these rules as the lifecycle of one order. Each bracketed label
names the rule that guards an operation. Follow [R3](#r3), the rule from the opening
section: a `Draft` order can hold zero lines, and the guard on `place()` means
a `Placed` order always holds at least one.

{{< diagram file="domain-model-vs-erd/05-order-lifecycle.svg" id="figure-5" >}}
**Figure 5.** The lifecycle of an `Order`. Rules [R1](#r1) through [R5](#r5) define when each operation is legal.
{{< /diagram >}}

While the domain model keeps this lifecycle as operations on `Order`, the
physical ERD records only where an order currently stands: a `status` value
and its lines. The rest of this example builds both for the `Ordering`
context.

## How business rules shape the Order domain model

Once the rules are clear, the structure of the domain model follows directly
from them. Every boundary in Figure 6 exists to protect one or more invariants
from [R1](#r1) through [R5](#r5).

{{< diagram file="domain-model-vs-erd/06-order-aggregate.svg" id="figure-6" >}}
**Figure 6.** The `Order` domain model implements [R1](#r1) through [R5](#r5). Primary keys, foreign keys, and SQL column types do not appear here.
{{< /diagram >}}

**Aggregates define consistency boundaries.** An **aggregate** is a cluster of
objects that changes together in one transaction. `Order` and `OrderLine`
belong inside the same aggregate because [R1](#r1) and [R3](#r3) require checking the
order's status and its lines together. `Order` is the **aggregate root**,
which means external callers never modify an `OrderLine` directly. Every
change enters through an operation on `Order`.

**Value objects protect meaning without identity.** A **value object** is an
immutable concept defined only by its attribute values. Two `Money` objects
with the same amount and currency are equal, and neither needs a database ID.
Modeling `Money`, `Address`, `Quantity`, and `OrderStatus` as value objects
stops invalid values, such as a zero quantity or mixed currencies, from ever
entering the model.

**Other contexts stay outside the boundary.** `Customer` belongs to the
`Customers` context, and `Product` belongs to the `Catalog` context. Changing
a customer's email or a product's catalog price does not require updating an
existing order in the same transaction. Therefore, `Order` holds only a typed
`CustomerId`, and `OrderLine` holds a `ProductId` along with the agreed
`unit_price` at the time the line was added.

## Why the physical ERD looks different

After you design the domain model, design the physical ERD inside the
persistence adapter. One aggregate rarely maps to one table. Relational
databases normalize repeating child records into a second table, flatten value
objects into columns, add indexes for read queries, and track row versions for
concurrent writes.

Figure 7 shows a physical ERD for the exact same `Order` aggregate. Notice that
`orders` and `order_lines` store one aggregate across two tables. Notice also
that `customer_id` and `product_id` are plain `UUID` columns without
cross-context foreign keys, because the `Customers` and `Catalog` contexts own
their own storage.

{{< diagram file="domain-model-vs-erd/07-physical-erd.svg" id="figure-7" >}}
**Figure 7.** Physical ERD for the `Ordering` context. `SqlOrderAdapter` maps one aggregate across two tables.
{{< /diagram >}}

<div class="wide">
<table>
<thead><tr><th>Domain model (core)</th><th>Physical ERD (adapter)</th><th>How SqlOrderAdapter translates it</th></tr></thead>
<tbody>
<tr><td><code>Order</code> and <code>OrderLine</code></td><td><code>orders</code> and <code>order_lines</code></td><td>Saves both tables atomically in one transaction using <code>order_id</code>.</td></tr>
<tr><td><code>LineId</code> (local identity)</td><td><code>PK(order_id, line_id)</code></td><td><code>OrderLine</code> has identity only inside one order, forming a composite key.</td></tr>
<tr><td><code>Address</code> (value object)</td><td><code>ship_street</code> to <code>ship_country</code></td><td>Flattens four fields into columns on <code>orders</code> with no separate table.</td></tr>
<tr><td><code>Money</code> (value object)</td><td><code>orders.currency</code> and <code>unit_amount</code></td><td>Stores currency once on <code>orders</code> and rebuilds <code>Money</code> on load.</td></tr>
<tr><td><code>Order.total()</code> (derived)</td><td><code>orders.total_amount</code> (optional)</td><td>Computes the total in the domain and caches it only for reporting queries.</td></tr>
<tr><td><em>Not in the domain model</em></td><td><code>orders.version</code> and indexes</td><td>Tracks <code>version</code> in the adapter (or an opaque token) to catch concurrent writes.</td></tr>
</tbody>
</table>
</div>

## What belongs in storage

When you are unsure whether a field belongs in the domain model, ask one
question. Call it the storage independence test: **would the business still need this field if you changed the
storage technology?** A row `version` for optimistic locking fails that test
and belongs in the adapter. A customer-facing revision number passes it and
belongs in the domain. Apply the same test to constraints: a uniqueness
**rule** is domain logic, while a unique **index** is a storage mechanism.

<p class="part-label">Part 2</p>

## How to fix database leakage in a domain model

Follow these six steps to audit a domain diagram or domain package and remove
persistence coupling. Each step maps to one numbered defect on the broken
`Order` diagram in Figure 8.

{{< diagram file="domain-model-vs-erd/08-hybrid-diagram.svg" id="figure-8" >}}
**Figure 8.** A hybrid diagram of the same `Order` domain. Numbers 1 through 6 match the six repair steps below.
{{< /diagram >}}

### Remove database key labels and use typed identities {.step #step-1}

**Check:** Look for `PK`, `FK`, or raw join keys on domain classes, such as
`id PK`, `customer_id FK`, and `order_id FK`.

**Fix:** Delete every key annotation from the domain diagram. Give each entity
a typed domain identifier, such as `OrderId` or `LineId`. A field can keep its
column's name, as `customer_id` does; what changes is its type, a `CustomerId`
instead of a raw `UUID` behind an `FK` label. Move primary keys and foreign
keys to the physical ERD in the persistence adapter.

{{< diagram file="domain-model-vs-erd/08-hybrid-after-step-1.svg" id="figure-8-step-1" >}}
**Figure 8 after step 1.** Keys become typed identities: `OrderId`, `CustomerId`, `LineId`, and `ProductId`. Blue marks what this step changed. Red numbers mark the defects still left.
{{< /diagram >}}

### Replace raw SQL types with value objects {.step #step-2}

**Check:** Look for SQL column types or unconstrained primitives on business
fields, such as `status: VARCHAR(16)`, `total_amount: DECIMAL`, and
`quantity: INT`.

**Fix:** Replace each constrained field with a value object. Use `OrderStatus`
for valid lifecycle states, `Quantity` for positive counts, and `Money` for
amount and currency pairs. Validate the value inside the value object
constructor so invalid values cannot exist.

{{< diagram file="domain-model-vs-erd/08-hybrid-after-step-2.svg" id="figure-8-step-2" >}}
**Figure 8 after step 2.** SQL types become value objects: `OrderStatus`, `Money`, and `Quantity`. `Order` gains the `currency` that its `Money` values must use.
{{< /diagram >}}

### Remove synthetic identity from value objects {.step #step-3}

**Check:** Look for concepts without a lifecycle that appear as standalone
boxes with their own key, such as `Address` with `address_id PK` and
`order_id FK`.

**Fix:** Remove the synthetic ID and foreign key from `Address`. Embed
`Address` directly on `Order` as an immutable value object. Compare two
addresses by their field values, not by a database key.

{{< diagram file="domain-model-vs-erd/08-hybrid-after-step-3.svg" id="figure-8-step-3" >}}
**Figure 8 after step 3.** `Address` loses its keys and becomes a value object on `Order`.
{{< /diagram >}}

### Move storage fields and ORM metadata into the adapter {.step #step-4}

**Check:** Apply the storage independence test to every attribute. Look for
optimistic-locking fields such as `version INT`, query-only columns, or ORM
mappings such as SQLAlchemy's `mapped_column()` or a `__tablename__`.

**Fix:** Remove storage fields, query-only columns, and ORM mappings from
the domain classes. Map them inside `SqlOrderAdapter`. If you need optimistic
locking, track `version` inside the adapter or pass an opaque concurrency
token when you load and save the aggregate.

{{< diagram file="domain-model-vs-erd/08-hybrid-after-step-4.svg" id="figure-8-step-4" >}}
**Figure 8 after step 4.** `version` leaves the domain model, struck out here. `SqlOrderAdapter` tracks it now.
{{< /diagram >}}

### Draw the aggregate boundary and break external coupling {.step #step-5}

**Check:** Look for objects from other contexts or external systems nested
inside your aggregate, such as a `Customer` that carries billing and
payment-gateway fields like `gateway_ref`, pulled into the diagram and linked
to `Order`.

**Fix:** Draw one dashed boundary around the objects that share invariants
(`Order` and `OrderLine`). Move `Customer` outside that boundary, and keep
only `CustomerId` and `ProductId` inside it, so that `Customer` and `Product`
each stay in their own context. Isolate payment gateway fields inside a driven
adapter behind a port.

{{< diagram file="domain-model-vs-erd/08-hybrid-after-step-5.svg" id="figure-8-step-5" >}}
**Figure 8 after step 5.** A dashed boundary marks the `Order` aggregate. `Customer` moves to its own context and is referenced only by `CustomerId`, as `Product` is by `ProductId`.
{{< /diagram >}}

### Replace rule-bypassing setters with domain operations {.step #step-6}

**Check:** Inspect every public method. Removing `PK` and `FK` labels is not
enough if callers can invoke `set_status()`, `set_total()`, or `set_lines()`.
Those setters bypass rules [R1](#r1) through [R5](#r5).

**Fix:** Delete public setters that let callers create illegal states. Expose
intent-revealing operations on the aggregate root: `add_line()`,
`remove_line()`, `place()`, `cancel()`, and `total()`. Call those operations
from your application service:

```python
# PlaceOrderUseCase (application service)
def execute(self, order_id: OrderId) -> None:
    order = self._orders.get(order_id)
    order.place()             # enforces R3
    self._orders.save(order)  # writes both tables atomically
```

Define one repository port per aggregate root, not one repository per SQL
table.

{{< diagram file="domain-model-vs-erd/08-hybrid-after-step-6.svg" id="figure-8-step-6" >}}
**Figure 8 after step 6.** Setters give way to domain operations, and the total is derived by `total()`. This is the core of Figure 6, which also draws `create()` and the value objects `Money`, `OrderStatus`, and `Quantity`.
{{< /diagram >}}

## Verify the fixed domain model

When you finish all six steps, check your revised diagram and code against
these six questions. You should answer **yes** to all six.

<ul class="checklist">
<li><strong>Operations express business intent.</strong> Does the aggregate expose domain operations instead of raw setters?</li>
<li><strong>Invariants hold after every call.</strong> Does every operation reject invalid states and illegal transitions?</li>
<li><strong>Aggregate boundaries match transactions.</strong> Does each aggregate keep all of its rules true in one transaction?</li>
<li><strong>Storage stays outside the core.</strong> Are ORM mappings, PK and FK labels, and lock versions isolated in the persistence adapter?</li>
<li><strong>Value objects compare by value.</strong> Do immutable concepts such as <code>Money</code> and <code>Address</code> compare equal by their attributes with no synthetic ID?</li>
<li><strong>Domain experts recognize the model.</strong> Do every class name, operation name, and rule match the vocabulary of the bounded context?</li>
</ul>

## Keep the two models apart

A rule that lives in `Order.place()` holds for every caller, and a schema
change that stops at `SqlOrderAdapter` leaves the business logic alone. Those
two results are why the models stay apart. Start from the business rules, let
them shape the aggregate, and design the tables last. When a domain class gains
a new field, run the checklist again before the database starts to shape the
model.

## Further reading

- Eric Evans, [*Domain-Driven Design*](https://www.domainlanguage.com/ddd/)
  (2003). The source of entities, value objects, aggregates, and bounded
  contexts. His free [*DDD Reference*](https://www.domainlanguage.com/ddd/reference/)
  summarizes each pattern.
- Vaughn Vernon,
  ["Effective Aggregate Design"](https://www.dddcommunity.org/library/vernon_2011/)
  (2011). A three-part essay on how to model one aggregate, how aggregates
  relate to each other, and how to find better boundaries.
- Harry Percival and Bob Gregory,
  [*Architecture Patterns with Python*](https://www.cosmicpython.com/)
  (2020), free to read online. Its first chapter,
  [Domain Modeling](https://www.cosmicpython.com/book/chapter_01_domain_model.html),
  models how a retailer allocates order lines to stock in plain Python, with
  entities, value objects, and a domain service, before any database code.
- Martin Fowler,
  ["Anemic Domain Model"](https://martinfowler.com/bliki/AnemicDomainModel.html)
  (2003). Names the table-shaped model from Part 1: classes with getters and
  setters, and the business logic somewhere else.
