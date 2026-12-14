from html import escape


def barcode_svg(value):
    label = escape(str(value).strip().upper(), quote=True)
    if not label:
        raise ValueError("A barcode value is required.")
    module_width = 2
    x = 10
    bars = []
    for character in label:
        for bit in format(ord(character) & 0xFF, "08b"):
            if bit == "1":
                bars.append(
                    f'<rect x="{x}" y="10" width="{module_width}" height="50" fill="#000" />'
                )
            x += module_width
        x += module_width
    width = x + 10
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="80" viewBox="0 0 {width} 80" '
        f'role="img" aria-label="Barcode {label}">'
        f'<rect width="{width}" height="80" fill="#fff" />'
        + "".join(bars)
        + f'<text x="10" y="72" font-family="monospace" font-size="12">{label}</text>'
        + "</svg>"
    )
