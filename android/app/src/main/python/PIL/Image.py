"""Stand-in for PIL.Image (see __init__.py). reportlab only checks isinstance(x, Image.Image)."""


class Image:
    pass
