"""Draw Figure 8 of the post as it stands after each of the six repair steps.

Writes 08-hybrid-after-step-1.svg to 08-hybrid-after-step-6.svg beside this
file. The fixes accumulate: each drawing is the one before it with one more
step applied. Rows the step changed are drawn in the domain colour (class
"fix"), rows still broken in red with their defect number, and a row the step
removes is struck out.

The other eight diagrams of the post are drawn by hand; only these six are
generated, because they share one layout and differ only in which rows have
been fixed. Run it after changing the hybrid model:

    python3 diagrams/domain-model-vs-erd/steps.py
"""
import pathlib

here = pathlib.Path(__file__).parent

LABELS = {
    1: "Keys become typed identities: OrderId, CustomerId, LineId, and ProductId.",
    2: "SQL types become value objects: OrderStatus, Money, and Quantity; Order gains its currency.",
    3: "Address loses its keys and becomes a value object on Order.",
    4: "version leaves the domain model; SqlOrderAdapter tracks it.",
    5: "A dashed boundary marks the Order aggregate; Customer and Product sit in their own contexts.",
    6: "Setters give way to domain operations; the total is derived by total().",
}

def kind(fixed_at, s, broken_text, fixed_text):
    """Row text and style: broken before the step, blue at it, plain after."""
    if s < fixed_at:
        return broken_text, "bad"
    return fixed_text, "fix" if s == fixed_at else "ok"


def order_rows(s):
    attrs, ops = [], []
    t, k = kind(1, s, "id PK: UUID", "order_id: OrderId"); attrs.append((t, k, 1 if s < 1 else None))
    t, k = kind(1, s, "customer_id FK: UUID", "customer_id: CustomerId"); attrs.append((t, k, None))
    t, k = kind(2, s, "status: VARCHAR(16)", "status: OrderStatus"); attrs.append((t, k, 2 if s < 2 else None))
    if s >= 2:
        attrs.append(("currency: Currency", "fix" if s == 2 else "ok", None))
    if s < 6:
        t, k = kind(2, s, "total_amount: DECIMAL", "total: Money"); attrs.append((t, k, None))
    if s < 4:
        attrs.append(("version: INT", "bad", 4))
    elif s == 4:
        attrs.append(("version: INT", "gone", None))
    if s >= 3:
        attrs.append(("shipping_address: Address", "fix" if s == 3 else "ok", None))
    if s < 6:
        ops = [("+ set_status(s: string)", "bad", None),
               ("+ set_total(n: decimal)", "bad", 6),
               ("+ set_lines(list)", "bad", None)]
    else:
        ops = [(t, "fix", None) for t in ("+ add_line(product_id, quantity, …)", "+ remove_line(line_id)",
                                          "+ place()", "+ cancel()", "+ total(): Money")]
    return attrs, ops


CLS = {"bad": "m sm bad", "fix": "m sm dom b", "ok": "m sm", "mut": "sm mut", "gone": "m sm dom gone"}


def box(x, y, w, title, attrs, ops, style, title_cls="m b", header_fill=None, note=None):
    out, rows_y = [], y + 46
    h_rows = 18 * len(attrs) + (10 + 18 * len(ops) if ops else 0) + (16 if note else 0)
    h = 28 + 10 + h_rows + 8
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" class="box {style}"/>')
    if header_fill:
        out.append(f'<rect x="{x}" y="{y}" width="{w}" height="28" rx="4" class="{header_fill}"/>')
        title_cls += " inv"
    else:
        out.append(f'<line x1="{x}" y1="{y + 28}" x2="{x + w}" y2="{y + 28}" class="ln mut-ln"/>')
    out.append(f'<text x="{x + w / 2}" y="{y + 19}" text-anchor="middle" class="{title_cls}">{title}</text>')
    marks, yy = [], rows_y
    for t, k, m in attrs:
        out.append(f'<text x="{x + 12}" y="{yy}" class="{CLS[k]}">{t}</text>')
        if m: marks.append((x + w - 20, yy - 4, m))
        yy += 18
    if ops:
        out.append(f'<line x1="{x}" y1="{yy - 8}" x2="{x + w}" y2="{yy - 8}" class="ln mut-ln"/>')
        yy += 10
        for t, k, m in ops:
            out.append(f'<text x="{x + 12}" y="{yy}" class="{CLS[k]}">{t}</text>')
            if m: marks.append((x + w - 20, yy - 4, m))
            yy += 18
    if note:
        out.append(f'<text x="{x + 12}" y="{yy}" class="sm bad">{note}</text>')
    return out, y + h, marks


def svg(s):
    parts, marks = [], []
    attrs, ops = order_rows(s)
    head = "fill-bad" if s < 6 else "fill-dom"
    o, o_bottom, m = box(20, 20, 290, "Order", attrs, ops, "bad-box thick" if s < 6 else "dom-box thick", header_fill=head)
    parts += o; marks += m

    # Address: an entity with keys until step 3, then a value object.
    if s < 3:
        a, a_bottom, _ = box(370, 20, 200, "Address", [("address_id PK: UUID", "bad", None), ("order_id FK: UUID", "bad", None), ("street, city, postal…", "mut", None)], [], "bad-box")
        parts += a
        marks.append((566, 24, 3))
        parts.append(f'<line x1="310" y1="84" x2="370" y2="70" class="ln mut-ln"/>')
    else:
        k = "fix" if s == 3 else "ok"
        cls = "m sm vo b" if s == 3 else "m sm vo"
        a, a_bottom, _ = box(370, 20, 200, "«VO» Address", [("street, city,", k, None), ("postal_code, country", k, None)], [], "vo-box", title_cls=cls)
        parts += a
        parts.append(f'<line x1="310" y1="{66 + 18 * (len(attrs) - 1) - 4}" x2="370" y2="70" class="ln vo-ln dot"/>')

    # OrderLine.
    if s < 1:
        rows = [("order_id FK, line_id PK", "bad", None), ("product_id FK: UUID", "bad", None), ("quantity, unit_amount", "bad", None)]
    elif s < 2:
        rows = [("line_id: LineId", "fix", None), ("product_id: ProductId", "fix", None), ("quantity, unit_amount", "bad", None)]
    else:
        q = "fix" if s == 2 else "ok"
        rows = [("line_id: LineId", "ok", None), ("product_id: ProductId", "ok", None), ("quantity: Quantity", q, None), ("unit_price: Money", q, None)]
    l_ops = [("+ line_total(): Money", "fix", None)] if s >= 6 else []
    note = None if s >= 6 else ("No operations or VOs" if s < 2 else "No operations")
    ol, ol_bottom, _ = box(370, 128, 200, "OrderLine", rows, l_ops, "box", note=note)
    parts += ol
    parts.append('<line x1="310" y1="160" x2="370" y2="160" class="ln mut-ln"/>')

    # Customer: pulled in until step 5, then outside in its own context, beside Product.
    if s < 5:
        c, c_bottom, _ = box(595, 40, 155, "Customer (pulled in)",
                             [("id PK: UUID", "bad", None), ("email: VARCHAR(255)", "bad", None),
                              ("billing_tier: TEXT", "bad", None), ("gateway_ref: TEXT", "bad", None)],
                             [], "bad-box", title_cls="m sm b", note="No aggregate boundary")
        parts += c
        marks.append((746, 44, 5))
        parts.append('<polyline points="300,20 330,8 585,8 620,40" class="ln bad-ln dash"/>')
        bottom = max(o_bottom, ol_bottom, c_bottom)
    else:
        hi = " dom" if s == 5 else ""
        parts += ['<text x="675" y="40" text-anchor="middle" class="lbl mut">Other contexts</text>',
                  '<rect x="600" y="52" width="150" height="66" rx="4" class="box dash mut-box"/>',
                  '<text x="675" y="72" text-anchor="middle" class="b">Customer</text>',
                  '<text x="675" y="89" text-anchor="middle" class="sm">Customers context</text>',
                  f'<text x="675" y="107" text-anchor="middle" class="m sm{hi}">by CustomerId</text>',
                  '<rect x="600" y="138" width="150" height="66" rx="4" class="box dash mut-box"/>',
                  '<text x="675" y="158" text-anchor="middle" class="b">Product</text>',
                  '<text x="675" y="175" text-anchor="middle" class="sm">Catalog context</text>',
                  f'<text x="675" y="193" text-anchor="middle" class="m sm{hi}">by ProductId</text>']
        bottom = max(o_bottom, ol_bottom) + 30
        width = "2" if s == 5 else "1.5"
        parts.insert(0, f'<rect x="8" y="8" width="576" height="{bottom - 8}" rx="6" class="zone dom-zone dash" style="stroke-width:{width}"/>')
        parts.append(f'<text x="576" y="{bottom - 9}" text-anchor="end" class="sm dom{" b" if s == 5 else ""}">Order aggregate</text>')

    for x, y, n in marks:
        parts.append(f'<g class="mk"><circle cx="{x}" cy="{y}" r="9"/><text x="{x}" y="{y + 4}">{n}</text></g>')

    h = bottom + 12
    label = f"Figure 8 after step {s}: {LABELS[s]}"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 {h}" role="img" aria-label="{label}">\n  '
            + "\n  ".join(parts) + "\n</svg>\n")


if __name__ == "__main__":
    for s in range(1, 7):
        (here / f"08-hybrid-after-step-{s}.svg").write_text(svg(s))
    print("wrote 08-hybrid-after-step-1.svg to 08-hybrid-after-step-6.svg")
